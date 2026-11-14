from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .bonus import convert_bonus_points, expire_bonus_points
from .forms import BonusRedemptionForm, ProfileForm
from .models import Profile


def register(request):
    form = UserCreationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.save())
        return redirect('index')

    return render(request, 'users/register.html', {'form': form})


def user_login(request):
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.get_user())
        next_url = request.POST.get('next') or request.GET.get('next')
        if next_url and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
        ):
            return redirect(next_url)
        return redirect('index')

    return render(request, 'users/login.html', {'form': form})


@login_required(login_url='login')
def profile(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    profile = expire_bonus_points(profile)

    if request.method == 'POST':
        if request.POST.get('delete_avatar') == '1':
            if profile.avatar:
                profile.avatar.delete(save=True)
            return redirect('profile')

        form = ProfileForm(
            request.POST,
            request.FILES,
            instance=profile
        )

        if form.is_valid():
            form.save()
            return redirect('profile')

    else:
        form = ProfileForm(instance=profile)

    return render(request, 'users/profile.html', {'form': form, 'profile': profile})


@login_required(login_url='login')
@require_POST
def redeem_bonus_points(request):
    form = BonusRedemptionForm(request.POST)
    profile, _ = Profile.objects.get_or_create(user=request.user)
    profile = expire_bonus_points(profile)

    if not form.is_valid():
        messages.error(request, 'Укажи целое количество баллов для обмена.')
        return redirect('profile')

    try:
        points = form.cleaned_data['points']
        profile, redemption = convert_bonus_points(profile, points)
    except ValueError as error:
        messages.error(request, str(error))
    else:
        messages.success(
            request,
            f'{redemption.points_spent} баллов обменяны на {redemption.rubles_earned} ₽.',
        )

    return redirect('profile')


def user_logout(request):
    if request.method == 'POST':
        logout(request)

    return redirect('index')
