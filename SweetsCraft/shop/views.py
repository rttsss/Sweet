from decimal import Decimal
from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import ReviewForm
from .models import Product, ProductVariant, Review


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
            'product_variants': product.variants.all(),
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


def cart_add(request, product_id):
    if not request.user.is_authenticated:
        return redirect('login')

    product = get_object_or_404(
        Product.objects.prefetch_related('variants'),
        pk=product_id,
    )
    variants = list(product.variants.all())
    requested_variant_id = request.POST.get('variant_id')
    variant = next(
        (item for item in variants if str(item.pk) == requested_variant_id),
        None,
    ) if requested_variant_id else next(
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


def cart_clear(request):
    _save_cart(request, {})
    return redirect('cart_detail')
