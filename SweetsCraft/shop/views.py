from django.shortcuts import render

from .models import Product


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
