from django import forms
from .models import Profile


class ProfileForm(forms.ModelForm):
    birth_date = forms.DateField(
        label='Дата рождения',
        required=False,
        input_formats=['%Y-%m-%d'],
        widget=forms.DateInput(
            format='%Y-%m-%d',
            attrs={'type': 'date'},
        ),
    )

    class Meta:
        model = Profile
        fields = ['nickname', 'birth_date', 'avatar']

        labels = {
            'nickname': 'Никнейм',
            'birth_date': 'Дата рождения',
            'avatar': 'Изменить аватарку',
        }

        widgets = {
            'nickname': forms.TextInput(attrs={
                'placeholder': 'Введите никнейм',
                'autocomplete': 'off',
            }),
            'avatar': forms.FileInput(attrs={
                'accept': 'image/*',
            }),
        }
