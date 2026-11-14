from django.contrib import admin
from .models import (
    BonusGameAttempt,
    BonusPointLot,
    BonusPointRedemption,
    Profile,
)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'nickname', 'bonus_points', 'bonus_rubles')
    search_fields = ('user__username', 'nickname')


admin.site.register(BonusGameAttempt)
admin.site.register(BonusPointLot)
admin.site.register(BonusPointRedemption)
