from django.core.validators import MinValueValidator
from django.db import models
from django.contrib.auth.models import User


class Profile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile'
    )

    nickname = models.CharField(
        max_length=50,
        blank=True,
        verbose_name='Никнейм'
    )

    birth_date = models.DateField(
        blank=True,
        null=True,
        verbose_name='Дата рождения'
    )

    avatar = models.ImageField(
        upload_to='avatars/',
        blank=True,
        null=True,
        verbose_name='Аватар'
    )

    bonus_points = models.PositiveIntegerField(
        default=0,
        verbose_name='Бонусные баллы'
    )
    bonus_rubles = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name='Бонусные рубли'
    )

    def __str__(self):
        return self.nickname or self.user.username


class BonusGameAttempt(models.Model):
    profile = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name='game_attempts',
        verbose_name='Профиль'
    )
    played_on = models.DateField(verbose_name='Дата игры')
    attempt_number = models.PositiveSmallIntegerField(verbose_name='Номер попытки')
    score = models.PositiveIntegerField(default=0, verbose_name='Баллы за игру')
    started_at = models.DateTimeField(auto_now_add=True, verbose_name='Начало игры')
    completed_at = models.DateTimeField(blank=True, null=True, verbose_name='Завершение игры')

    class Meta:
        verbose_name = 'Попытка в бонусной игре'
        verbose_name_plural = 'Попытки в бонусной игре'
        ordering = ['-played_on', 'attempt_number']
        constraints = [
            models.UniqueConstraint(
                fields=['profile', 'played_on', 'attempt_number'],
                name='unique_daily_game_attempt'
            )
        ]

    def __str__(self):
        return f'{self.profile} — {self.played_on}, попытка {self.attempt_number}'


class BonusPointLot(models.Model):
    profile = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name='bonus_point_lots',
        verbose_name='Профиль'
    )
    attempt = models.OneToOneField(
        BonusGameAttempt,
        on_delete=models.CASCADE,
        related_name='point_lot',
        verbose_name='Игровая попытка'
    )
    points_earned = models.PositiveIntegerField(verbose_name='Начислено баллов')
    points_remaining = models.PositiveIntegerField(verbose_name='Осталось баллов')
    earned_at = models.DateTimeField(verbose_name='Дата начисления')
    expires_at = models.DateTimeField(verbose_name='Сгорают')

    class Meta:
        verbose_name = 'Партия бонусных баллов'
        verbose_name_plural = 'Партии бонусных баллов'
        ordering = ['expires_at', 'earned_at']
        indexes = [
            models.Index(fields=['profile', 'expires_at']),
            models.Index(fields=['profile', 'points_remaining']),
        ]

    def __str__(self):
        return f'{self.profile}: {self.points_remaining}/{self.points_earned} до {self.expires_at:%d.%m.%Y}'


class BonusPointRedemption(models.Model):
    profile = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name='bonus_redemptions',
        verbose_name='Профиль'
    )
    points_spent = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='Списано баллов'
    )
    rubles_earned = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name='Начислено рублей'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата обмена')

    class Meta:
        verbose_name = 'Обмен баллов'
        verbose_name_plural = 'Обмены баллов'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.profile}: {self.points_spent} баллов → {self.rubles_earned} ₽'
