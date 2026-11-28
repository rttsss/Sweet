from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ReviewForm
from .models import Product, Review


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
