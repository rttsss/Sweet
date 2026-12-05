import json
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Avg, Count
from django.http import HttpResponse, JsonResponse
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt

from .forms import ReviewForm
from .models import Order, OrderItem, Product, ProductVariant, Review
from .payments import PaymentError, create_payment, get_payment
from users.bonus import (
    expire_bonus_points,
    game_local_date,
    game_summary,
    one_month_from,
)
from users.models import BonusGameAttempt, BonusPointLot, Profile


def _save_cart(request, cart):
    request.session['cart'] = cart
    request.session['cart_count'] = sum(cart.values())


def cart_detail(request):
    cart = request.session.get('cart', {})
    variants = ProductVariant.objects.filter(
        pk__in=cart
    ).select_related('product', 'product__category')
    variants_by_id = {str(variant.pk): variant for variant in variants}

    items = []
    total = Decimal('0.00')
    clean_cart = {}
    for variant_id, quantity in cart.items():
        variant = variants_by_id.get(str(variant_id))
        if not variant:
            continue

        try:
            quantity = max(1, int(quantity))
        except (TypeError, ValueError):
            continue
        subtotal = variant.price * quantity
        total += subtotal
        clean_cart[str(variant.pk)] = quantity
        items.append({'variant': variant, 'quantity': quantity, 'subtotal': subtotal})

    if clean_cart != cart:
        _save_cart(request, clean_cart)

    return render(request, 'cart.html', {'items': items, 'total': total})


@require_POST
def cart_add(request, product_id):
    if not request.user.is_authenticated:
        return redirect('login')

    product = get_object_or_404(
        Product.objects.prefetch_related('variants'),
        pk=product_id,
    )
    variants = list(product.variants.all())
    variant = next(
        (item for item in variants if item.variant_type == 'piece'),
        variants[0] if variants else None,
    )
    if variant:
        cart = request.session.get('cart', {})
        variant_id = str(variant.pk)
        cart[variant_id] = int(cart.get(variant_id, 0)) + 1
        _save_cart(request, cart)

    next_url = request.POST.get('next')
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
    ):
        return redirect(next_url)
    return redirect(reverse('cart_detail'))


@require_POST
def cart_change(request, variant_id):
    cart = request.session.get('cart', {})
    key = str(variant_id)
    if key in cart:
        action = request.POST.get('action')
        try:
            quantity = max(1, int(cart[key]))
        except (TypeError, ValueError):
            cart.pop(key)
            _save_cart(request, cart)
            return redirect('cart_detail')
        if action == 'increase':
            cart[key] = quantity + 1
        elif action == 'decrease':
            if quantity <= 1:
                cart.pop(key)
            else:
                cart[key] = quantity - 1
        elif action == 'remove':
            cart.pop(key)
        _save_cart(request, cart)
    return redirect('cart_detail')


@require_POST
def cart_clear(request):
    _save_cart(request, {})
    return redirect('cart_detail')


@login_required(login_url='login')
@require_POST
def checkout(request):
    cart = request.session.get('cart', {})
    variant_ids = [key for key in cart if str(key).isdigit()]
    variants = ProductVariant.objects.filter(pk__in=variant_ids).select_related('product')
    variant_map = {str(variant.pk): variant for variant in variants}
    lines = []
    total = Decimal('0.00')

    for variant_id, raw_quantity in cart.items():
        variant = variant_map.get(str(variant_id))
        if not variant:
            continue
        try:
            quantity = int(raw_quantity)
        except (TypeError, ValueError):
            continue
        if quantity < 1 or quantity > 99:
            continue
        lines.append((variant, quantity))
        total += variant.price * quantity

    if not lines:
        messages.error(request, 'Корзина пуста. Добавьте товары перед покупкой.')
        return redirect('cart_detail')

    order = Order.objects.create(
        user=request.user,
        total=total,
        status=Order.Status.PENDING,
    )
    OrderItem.objects.bulk_create([
        OrderItem(
            order=order,
            product_name=variant.product.name,
            variant_name=variant.get_variant_type_display(),
            unit_price=variant.price,
            quantity=quantity,
        )
        for variant, quantity in lines
    ])

    return_url = request.build_absolute_uri(
        reverse('order_success', kwargs={'order_id': order.pk})
    )
    try:
        payment = create_payment(order, return_url)
        confirmation_url = payment.get('confirmation', {}).get('confirmation_url')
        if not payment.get('id') or not confirmation_url:
            raise PaymentError('Платёжный сервис не вернул ссылку на оплату.')
    except PaymentError as error:
        order.status = Order.Status.CANCELED
        order.save(update_fields=['status'])
        messages.error(request, str(error))
        return redirect('cart_detail')

    order.payment_id = payment['id']
    order.save(update_fields=['payment_id'])
    return redirect(confirmation_url)


def _sync_order_payment(order, payment):
    if order.status == Order.Status.PAID:
        return True
    if order.status != Order.Status.PENDING:
        return False
    if (
        payment.get('id') != order.payment_id
        or payment.get('metadata', {}).get('order_id') != str(order.pk)
        or payment.get('amount', {}).get('currency') != 'RUB'
    ):
        return False
    try:
        paid_amount = Decimal(payment.get('amount', {}).get('value', '0'))
    except (ArithmeticError, TypeError):
        return False
    if paid_amount != order.total:
        return False

    if payment.get('status') == 'succeeded':
        order.status = Order.Status.PAID
        order.save(update_fields=['status'])
        return True
    if payment.get('status') == 'canceled':
        order.status = Order.Status.CANCELED
        order.save(update_fields=['status'])
    return False


@login_required(login_url='login')
def order_success(request, order_id):
    order = get_object_or_404(Order, pk=order_id, user=request.user)
    if order.status == Order.Status.PENDING and order.payment_id:
        try:
            _sync_order_payment(order, get_payment(order.payment_id))
        except PaymentError:
            pass

    if order.status == Order.Status.PAID:
        request.session.pop('cart', None)
        request.session['cart_count'] = 0
    return render(request, 'order_success.html', {'order': order})


@csrf_exempt
@require_POST
def payment_webhook(request):
    try:
        notification = json.loads(request.body.decode())
        payment_id = notification['object']['id']
    except (json.JSONDecodeError, UnicodeDecodeError, KeyError, TypeError):
        return HttpResponse(status=400)

    try:
        payment = get_payment(payment_id)
    except PaymentError:
        return HttpResponse(status=503)

    order_id = payment.get('metadata', {}).get('order_id')
    order = Order.objects.filter(pk=order_id, payment_id=payment_id).first()
    if not order:
        return HttpResponse(status=404)
    _sync_order_payment(order, payment)
    return HttpResponse(status=200)


def index(request):
    cake = Product.objects.filter(
        category__section='cake'
    ).exclude(
        slug='blueberry-lavender-cake'
    ).order_by('?').first()

    return render(request, 'index.html', {'cakes': [cake] if cake else []})


def catalog(request):
    products = Product.objects.select_related('category').prefetch_related(
        'variants'
    ).order_by('category__section', 'name')
    return render(request, 'catalog.html', {'products': products})


def _product_list(request, section, title):
    products = Product.objects.filter(
        category__section=section
    ).select_related('category').prefetch_related('variants')

    return render(
        request,
        'category.html',
        {
            'title': title,
            'eyebrow': f'Каталог / {title}',
            'products': products,
            'back_label': 'Вернуться ко всем товарам',
        },
    )


def cake_list(request):
    return _product_list(request, 'cake', 'Торты')


def dessert_list(request):
    return _product_list(request, 'dessert', 'Десерты')


def drink_list(request):
    return _product_list(request, 'drink', 'Напитки')


def _render_product_detail(request, slug, section, detail_kind):
    product = get_object_or_404(
        Product.objects.select_related('category').prefetch_related('variants'),
        slug=slug,
        category__section=section,
    )

    reviews = product.reviews.select_related(
        'user',
        'user__profile',
    ).order_by('-created_at')

    user_review = None
    if request.user.is_authenticated:
        user_review = reviews.filter(user=request.user).first()

    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect('login')

        form = ReviewForm(request.POST, instance=user_review)

        if form.is_valid():
            review = form.save(commit=False)
            review.product = product
            review.user = request.user
            review.save()
            return redirect(request.path)

    else:
        form = ReviewForm(instance=user_review)

    review_stats = reviews.aggregate(
        average=Avg('rating'),
        count=Count('id'),
    )

    return render(
        request,
        'cake_detail.html',
        {
            'cake': product,
            'detail_kind': detail_kind,
            'reviews': reviews,
            'review_form': form,
            'user_review': user_review,
            'average_rating': review_stats['average'],
            'review_count': review_stats['count'],
        },
    )


def cake_detail(request, slug):
    return _render_product_detail(request, slug, 'cake', 'cake')


def dessert_detail(request, slug):
    return _render_product_detail(request, slug, 'dessert', 'dessert')


def drink_detail(request, slug):
    return _render_product_detail(request, slug, 'drink', 'drink')


@login_required(login_url='login')
def game(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    profile = expire_bonus_points(profile)
    summary = game_summary(profile)
    return render(
        request,
        'game.html',
        {'profile': profile, **summary},
    )


@login_required(login_url='login')
@require_POST
def game_start(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    played_on = game_local_date()

    with transaction.atomic():
        profile = Profile.objects.select_for_update().get(pk=profile.pk)
        profile = expire_bonus_points(profile)
        summary = game_summary(profile, played_on)
        if not summary['attempts_remaining']:
            return JsonResponse(
                {'error': 'На сегодня попытки закончились.', **summary},
                status=409,
            )

        attempt_number = summary['attempts_used'] + 1
        attempt = BonusGameAttempt.objects.create(
            profile=profile,
            played_on=played_on,
            attempt_number=attempt_number,
        )
        summary = game_summary(profile, played_on)

    return JsonResponse({
        'attempt_id': attempt.pk,
        'attempt_number': attempt_number,
        'bonus_points': profile.bonus_points,
        **summary,
    })


@login_required(login_url='login')
@require_POST
def game_finish(request):
    try:
        payload = json.loads(request.body or '{}')
        attempt_id = payload.get('attempt_id')
        score = payload.get('score')
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({'error': 'Не удалось прочитать результат игры.'}, status=400)

    if (
        not isinstance(attempt_id, int)
        or isinstance(attempt_id, bool)
        or not isinstance(score, int)
        or isinstance(score, bool)
        or score < 0
        or score > 300
    ):
        return JsonResponse({'error': 'Некорректный результат игры.'}, status=400)

    profile, _ = Profile.objects.get_or_create(user=request.user)
    now = timezone.now()
    with transaction.atomic():
        profile = Profile.objects.select_for_update().get(pk=profile.pk)
        profile = expire_bonus_points(profile, now=now)
        attempt = BonusGameAttempt.objects.select_for_update().filter(
            pk=attempt_id,
            profile=profile,
        ).first()
        if not attempt:
            return JsonResponse(
                {'error': 'Игровая попытка не найдена.'},
                status=404,
            )

        if attempt.completed_at:
            if attempt.score != score:
                return JsonResponse({'error': 'Результат этой попытки уже сохранён.'}, status=409)
        else:
            attempt.score = score
            attempt.completed_at = now
            attempt.save(update_fields=['score', 'completed_at'])

            if score:
                BonusPointLot.objects.create(
                    profile=profile,
                    attempt=attempt,
                    points_earned=score,
                    points_remaining=score,
                    earned_at=now,
                    expires_at=one_month_from(now),
                )
                profile.bonus_points += score
                profile.save(update_fields=['bonus_points'])

        summary = game_summary(profile)

    return JsonResponse({
        'attempt_points': score,
        'bonus_points': profile.bonus_points,
        'expires_on': game_local_date(one_month_from(now)).isoformat() if score else None,
        **summary,
    })


@login_required
@require_POST
def delete_review(request, review_id):
    review = get_object_or_404(
        Review.objects.select_related('product__category'),
        pk=review_id,
        user=request.user,
    )

    product = review.product
    section = product.category.section

    review.delete()

    detail_urls = {
        'cake': 'cake_detail',
        'dessert': 'dessert_detail',
        'drink': 'drink_detail',
    }
    return redirect(detail_urls[section], slug=product.slug)
