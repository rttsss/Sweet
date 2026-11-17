from functools import cached_property
import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Category(models.Model):
    SECTION_CHOICES = [
        ('cake', 'Торты'),
        ('dessert', 'Десерты'),
        ('drink', 'Напитки'),
    ]

    section = models.CharField(
        max_length=20,
        choices=SECTION_CHOICES,
        verbose_name='Раздел каталога'
    )
    name = models.CharField(
        max_length=100,
        verbose_name='Тип товара'
    )

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'
        ordering = ['section', 'name']
        constraints = [
            models.UniqueConstraint(
                fields=['section', 'name'],
                name='unique_category_per_section'
            )
        ]

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='products',
        verbose_name='Категория'
    )

    slug = models.SlugField(
        max_length=150,
        unique=True,
        verbose_name='URL товара'
    )
    name = models.CharField(
        max_length=200,
        verbose_name='Название'
    )
    catalog_title = models.CharField(
        max_length=200,
        verbose_name='Название в каталоге'
    )

    image = models.CharField(
        max_length=255,
        blank=True,
        verbose_name='Изображение'
    )
    composition = models.TextField(verbose_name='Состав')

    calories = models.CharField(max_length=30, blank=True, verbose_name='Калорийность')
    proteins = models.CharField(max_length=30, blank=True, verbose_name='Белки')
    fats = models.CharField(max_length=30, blank=True, verbose_name='Жиры')
    carbs = models.CharField(max_length=30, blank=True, verbose_name='Углеводы')

    transparent = models.BooleanField(default=False, verbose_name='Прозрачный фон')
    mark = models.CharField(max_length=10, blank=True, verbose_name='Значок')
    price_note = models.TextField(blank=True, verbose_name='Примечание к цене')

    class Meta:
        verbose_name = 'Товар'
        verbose_name_plural = 'Товары'
        ordering = ['name']

    def __str__(self):
        return self.name

    @cached_property
    def _variants_by_type(self):
        return {variant.variant_type: variant for variant in self.variants.all()}

    @property
    def price_piece(self):
        variant = self._variants_by_type.get('piece')
        if variant:
            return f'{variant.price:.0f} ₽'
        return ''

    @property
    def price_unit(self):
        variant = self._variants_by_type.get('piece')
        return variant.unit if variant else ''

    @property
    def price_full(self):
        variant = self._variants_by_type.get('whole')
        if variant:
            return f'{variant.price:.0f} ₽'
        return None

    @property
    def portion(self):
        variant = self._variants_by_type.get('whole')
        return variant.portion if variant else ''


class ProductVariant(models.Model):
    VARIANT_CHOICES = [
        ('piece', 'Порция / штука'),
        ('whole', 'Целый товар'),
    ]

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='variants',
        verbose_name='Товар'
    )
    variant_type = models.CharField(
        max_length=10,
        choices=VARIANT_CHOICES,
        verbose_name='Тип варианта'
    )
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        verbose_name='Цена'
    )
    unit = models.CharField(
        max_length=50,
        blank=True,
        verbose_name='Единица измерения'
    )
    portion = models.CharField(
        max_length=50,
        blank=True,
        verbose_name='Количество порций'
    )

    class Meta:
        verbose_name = 'Вариант товара'
        verbose_name_plural = 'Варианты товаров'
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'variant_type'],
                name='unique_variant_type_per_product'
            )
        ]

    def __str__(self):
        return f'{self.product.name} — {self.get_variant_type_display()}'


class Review(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='reviews',
        verbose_name='Товар'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='product_reviews',
        verbose_name='Пользователь'
    )
    rating = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5)
        ],
        verbose_name='Оценка'
    )
    text = models.TextField(verbose_name='Текст отзыва')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    @property
    def is_edited(self):
        return (self.updated_at - self.created_at).total_seconds() > 2

    class Meta:
        verbose_name = 'Отзыв'
        verbose_name_plural = 'Отзывы'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'user'],
                name='unique_review_per_user_product'
            )
        ]

    def __str__(self):
        return f'{self.user} — {self.product.name}: {self.rating}/5'


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Ожидает оплаты'
        PAID = 'paid', 'Оплачен'
        CANCELED = 'canceled', 'Отменён'
        DEMO_PAID = 'demo_paid', 'Демо оплата'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='orders',
        verbose_name='Покупатель',
    )
    total = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Сумма')
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name='Статус',
    )
    payment_id = models.CharField(max_length=100, blank=True, verbose_name='ID платежа')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создан')

    class Meta:
        verbose_name = 'Заказ'
        verbose_name_plural = 'Заказы'
        ordering = ['-created_at']

    def __str__(self):
        return f'Заказ {self.pk} — {self.get_status_display()}'


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='Заказ',
    )
    product_name = models.CharField(max_length=200, verbose_name='Товар')
    variant_name = models.CharField(max_length=100, blank=True, verbose_name='Вариант')
    unit_price = models.DecimalField(max_digits=8, decimal_places=2, verbose_name='Цена')
    quantity = models.PositiveSmallIntegerField(verbose_name='Количество')

    class Meta:
        verbose_name = 'Позиция заказа'
        verbose_name_plural = 'Состав заказа'

    def __str__(self):
        return f'{self.product_name} × {self.quantity}'
