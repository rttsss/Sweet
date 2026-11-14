import calendar
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import BonusPointLot, BonusPointRedemption, Profile

GAME_TIME_ZONE = ZoneInfo('Asia/Vladivostok')


def game_local_date(value=None):
    return timezone.localtime(value or timezone.now(), GAME_TIME_ZONE).date()


def one_month_from(value):
    value = timezone.localtime(value, GAME_TIME_ZONE)
    month = value.month % 12 + 1
    year = value.year + (value.month == 12)
    day = min(value.day, calendar.monthrange(year, month)[1])
    return value.replace(year=year, month=month, day=day)


@transaction.atomic
def expire_bonus_points(profile, now=None):
    now = now or timezone.now()
    profile = Profile.objects.select_for_update().get(pk=profile.pk)
    expired_lots = list(
        BonusPointLot.objects.select_for_update().filter(
            profile=profile,
            points_remaining__gt=0,
            expires_at__lte=now,
        )
    )
    expired_points = sum(lot.points_remaining for lot in expired_lots)

    if expired_points:
        BonusPointLot.objects.filter(
            pk__in=[lot.pk for lot in expired_lots]
        ).update(points_remaining=0)
        profile.bonus_points = max(0, profile.bonus_points - expired_points)
        profile.save(update_fields=['bonus_points'])

    return profile


@transaction.atomic
def convert_bonus_points(profile, points):
    now = timezone.now()
    profile = expire_bonus_points(profile, now=now)
    if points < 1 or points > profile.bonus_points:
        raise ValueError('Недостаточно бонусных баллов для обмена.')

    lots = list(
        BonusPointLot.objects.select_for_update().filter(
            profile=profile,
            points_remaining__gt=0,
            expires_at__gt=now,
        ).order_by('expires_at', 'earned_at')
    )
    points_to_spend = points
    for lot in lots:
        spent = min(lot.points_remaining, points_to_spend)
        lot.points_remaining -= spent
        lot.save(update_fields=['points_remaining'])
        points_to_spend -= spent
        if not points_to_spend:
            break

    if points_to_spend:
        raise ValueError('Не удалось подтвердить доступный баланс баллов.')

    rubles = (Decimal(points) / Decimal('2')).quantize(Decimal('0.01'))
    profile.bonus_points -= points
    profile.bonus_rubles += rubles
    profile.save(update_fields=['bonus_points', 'bonus_rubles'])
    redemption = BonusPointRedemption.objects.create(
        profile=profile,
        points_spent=points,
        rubles_earned=rubles,
    )
    return profile, redemption


def game_summary(profile, played_on=None):
    played_on = played_on or game_local_date()
    attempts = profile.game_attempts.filter(played_on=played_on)
    points = attempts.filter(completed_at__isnull=False).aggregate(
        total=Sum('score')
    )['total'] or 0
    used_attempts = attempts.count()
    return {
        'today_points': points,
        'attempts_used': used_attempts,
        'attempts_remaining': max(0, 3 - used_attempts),
    }
