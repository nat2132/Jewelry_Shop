from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from .tokens import generate_token
from django.shortcuts import render, redirect, HttpResponseRedirect
from django.contrib import messages
from django.contrib.auth import login, logout, authenticate
from django.utils.encoding import force_bytes, force_str
from django.urls import reverse
from .models import *

USERNAME_MIN = 5
USERNAME_MAX = 10
PASSWORD_MIN = 6

def user_home(request):
    user = request.user
    return render(request, "user.html", {'user': user})

def _validate_signup(request, username, email, password, confirm_password, redirect_to):
    """Return None when valid, otherwise flash an error and return a redirect."""
    if CustomUser.objects.filter(username=username).exists():
        messages.error(request, "Username already exists!")
        return redirect(redirect_to)

    if CustomUser.objects.filter(email__iexact=email).exists():
        messages.error(request, "Email is already in use.")
        return redirect(redirect_to)

    if len(username) > USERNAME_MAX:
        messages.error(request, "Username is too long!")
        return redirect(redirect_to)

    if len(username) < USERNAME_MIN:
        messages.error(request, "Username is too short!")
        return redirect(redirect_to)

    if password != confirm_password:
        messages.error(request, "Passwords didn't match!")
        return redirect(redirect_to)

    if len(password) < PASSWORD_MIN:
        messages.error(request, "Password must be at least 6 characters long!")
        return redirect(redirect_to)

    if not username.isalnum():
        messages.error(request, "Username can only contain letters and numbers.")
        return redirect(redirect_to)

    return None

def user_signup(request):
    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        fname = (request.POST.get('fname') or '').strip()
        email = (request.POST.get('email') or '').strip()
        password = request.POST.get('password') or ''
        confirm_password = request.POST.get('confirm_password') or ''

        error = _validate_signup(request, username, email, password, confirm_password, 'user_signup')
        if error:
            return error

        # No email confirmation: the account is active right away and the
        # customer is signed in immediately.
        myuser = CustomUser.objects.create_user(username, email, password)
        myuser.first_name = fname
        myuser.full_name = fname
        myuser.is_active = True
        myuser.save()

        login(request, myuser)
        messages.success(request, f"Welcome, {fname or username}! Your account is ready.")
        return redirect('user_home')

    return render(request, "user_register.html")

def user_signin(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']

        regular_user = authenticate(username=username, password=password)

        if regular_user is not None and regular_user.is_active and not regular_user.is_admin:
            login(request, regular_user)
            messages.success(request, f"Welcome back, {regular_user.first_name or regular_user.username}!")
            return redirect('user_home')
        else:
            messages.error(request, "Invalid username or password!")
            return HttpResponseRedirect('/')
    else:
        return render(request, 'user_register.html')

def user_signout(request):
    logout(request)
    messages.success(request, "You have been signed out")
    return redirect('user_signup')

def user_activate(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        myuser = CustomUser.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, CustomUser.DoesNotExist):
        myuser = None

    if myuser is not None and generate_token.check_token(myuser, token):
        myuser.is_active = True
        myuser.save()
        login(request, myuser)
        messages.success(request, "Your account has been activated successfully!")
        return redirect('user_home')
    else:
        return render(request, 'activation_failed.html')

def user_password_reset(request):
    """Reset a customer password directly, without sending any email."""
    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        email = (request.POST.get('email') or '').strip()
        password = request.POST.get('password') or ''
        confirm_password = request.POST.get('confirm_password') or ''

        user = CustomUser.objects.filter(
            username=username, email__iexact=email, is_admin=False
        ).first()

        if user is None:
            messages.error(request, "No customer account matches that username and email.")
        elif not password or len(password) < PASSWORD_MIN:
            messages.error(request, "The new password must be at least 6 characters long.")
        elif password != confirm_password:
            messages.error(request, "The new password and confirmed password do not match.")
        else:
            user.set_password(password)
            user.save()
            messages.success(request, "Your password has been reset. Please sign in.")
            return redirect('user_signin')

    return render(request, 'password_reset.html')

def user_password_recovery(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = CustomUser.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, CustomUser.DoesNotExist):
        user = None

    if user is not None and generate_token.check_token(user, token):
        if request.method == 'POST':
            password = request.POST.get('password')
            confirm_password = request.POST.get('confirm_password')
            if password and confirm_password and password != confirm_password:
                messages.error(request, "The new password and confirmed password do not match.")
            elif password and len(password) < PASSWORD_MIN:
                messages.error(request, "The new password must be at least 6 in length.")
            else:
                user.set_password(password)
                user.save()
                messages.success(request, "Your password has been reset successfully.")
                return HttpResponseRedirect(reverse('user_signin'))
        return render(request, 'password_recovery.html', {'uidb64': uidb64, 'token': token})
    else:
        messages.error(request, "Invalid password reset link.")
        return HttpResponseRedirect(reverse('user_signin'))

def user_save_profile(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        first_name = request.POST.get('first_name', '')
        email = request.POST.get('email')
        password = request.POST.get('password')

        errors = []

        if len(username) > USERNAME_MAX:
            errors.append("Username is too long!")
        elif len(username) < USERNAME_MIN:
            errors.append("Username is too short!")

        if len(password) < PASSWORD_MIN:
            errors.append("Password length must be greater than 6!")

        if errors:
            for error in errors:
                messages.error(request, error)
            return HttpResponseRedirect(reverse('user_home'))

        user = request.user
        user.username = username
        user.first_name = first_name
        user.email = email

        if password:
            user.set_password(password)

        user.save()

        messages.success(request, "Profile updated successfully!")
        return HttpResponseRedirect(reverse('user_home'))

def admin_home(request):
    user = request.user
    return render(request, "admin.html", {'user': user})

def admin_signup(request):
    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        fname = (request.POST.get('fname') or '').strip()
        email = (request.POST.get('email') or '').strip()
        password = request.POST.get('password') or ''
        confirm_password = request.POST.get('confirm_password') or ''

        error = _validate_signup(request, username, email, password, confirm_password, 'admin_signup')
        if error:
            return error

        # No email confirmation: the admin account is active immediately.
        myuser = CustomUser.objects.create_user(username, email, password)
        myuser.first_name = fname
        myuser.full_name = fname
        myuser.is_active = True
        myuser.is_admin = True
        myuser.save()

        login(request, myuser)
        messages.success(request, f"Admin account ready. Welcome, {fname or username}!")
        return redirect('admin_home')

    return render(request, "admin_register.html")

def admin_signin(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']

        admin_user = authenticate(username=username, password=password)

        if admin_user is not None and admin_user.is_active and admin_user.is_admin:
            login(request, admin_user)
            messages.success(request, f"Welcome back, {admin_user.first_name or admin_user.username}!")
            return redirect('admin_home')
        else:
            messages.error(request, "Invalid admin username or password!")
            return HttpResponseRedirect(reverse('admin_signup'))
    else:
        return render(request, 'admin_register.html')

def admin_signout(request):
    logout(request)
    messages.success(request, "You have been signed out")
    return redirect('admin_signup')

def admin_activate(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        myuser = CustomUser.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, CustomUser.DoesNotExist):
        myuser = None

    if myuser is not None and generate_token.check_token(myuser, token):
        myuser.is_active = True
        myuser.save()
        login(request, myuser)
        messages.success(request, "Your admin account has been activated successfully!")
        return redirect('admin_home')
    else:
        return render(request, 'activation_failed.html')

def admin_password_reset(request):
    """Reset an admin password directly, without sending any email."""
    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        email = (request.POST.get('email') or '').strip()
        password = request.POST.get('password') or ''
        confirm_password = request.POST.get('confirm_password') or ''

        user = CustomUser.objects.filter(
            username=username, email__iexact=email, is_admin=True
        ).first()

        if user is None:
            messages.error(request, "No admin account matches that username and email.")
        elif not password or len(password) < PASSWORD_MIN:
            messages.error(request, "The new password must be at least 6 characters long.")
        elif password != confirm_password:
            messages.error(request, "The new password and confirmed password do not match.")
        else:
            user.set_password(password)
            user.save()
            messages.success(request, "Admin password has been reset. Please sign in.")
            return redirect('admin_signin')

    return render(request, 'password_reset.html')

def admin_password_recovery(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = CustomUser.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, CustomUser.DoesNotExist):
        user = None

    if user is not None and generate_token.check_token(user, token):
        if request.method == 'POST':
            password = request.POST.get('password')
            confirm_password = request.POST.get('confirm_password')
            if password and confirm_password and password != confirm_password:
                messages.error(request, "The new password and confirmed password do not match.")
            elif password and len(password) < PASSWORD_MIN:
                messages.error(request, "The new password must be at least 6 characters long.")
            else:
                user.set_password(password)
                user.save()
                messages.success(request, "Admin password has been reset successfully.")
                return HttpResponseRedirect(reverse('admin_signin'))
        return render(request, 'password_recovery.html', {'uidb64': uidb64, 'token': token})
    else:
        messages.error(request, "Invalid password reset link.")
        return HttpResponseRedirect(reverse('admin_signin'))

def admin_save_profile(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        first_name = request.POST.get('first_name', '')
        email = request.POST.get('email')
        password = request.POST.get('password')

        errors = []

        if len(username) > USERNAME_MAX:
            errors.append("Username is too long!")
        elif len(username) < USERNAME_MIN:
            errors.append("Username is too short!")

        if len(password) < PASSWORD_MIN:
            errors.append("Password length must be greater than 6!")

        if errors:
            for error in errors:
                messages.error(request, error)
            return HttpResponseRedirect(reverse('admin_home'))

        user = request.user
        user.username = username
        user.first_name = first_name
        user.email = email

        if password:
            user.set_password(password)

        user.save()

        messages.success(request, "Admin profile updated successfully!")
        return HttpResponseRedirect(reverse('admin_home'))
