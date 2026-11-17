from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product_name', 'variant_name', 'unit_price', 'quantity')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'total', 'status', 'payment_id', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('id', 'user__username')
    readonly_fields = ('id', 'user', 'total', 'status', 'payment_id', 'created_at')
    inlines = (OrderItemInline,)
