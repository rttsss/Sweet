from django import forms
from .models import Review


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'text']

        labels = {
            'rating': 'Оценка',
            'text': 'Ваш отзыв',
        }

        widgets = {
            'rating': forms.Select(
                choices=[
                    (5, '5 — Отлично'),
                    (4, '4 — Хорошо'),
                    (3, '3 — Нормально'),
                    (2, '2 — Плохо'),
                    (1, '1 — Очень плохо'),
                ]
            ),
            'text': forms.Textarea(
                attrs={
                    'rows': 4,
                    'placeholder': 'Поделитесь впечатлениями о товаре...',
                }
            ),
        }
