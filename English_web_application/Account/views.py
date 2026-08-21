from base64 import urlsafe_b64decode , urlsafe_b64encode
from django.shortcuts import render,redirect
from django.contrib.auth import login , authenticate , logout
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_str,force_bytes
from django.core.mail import send_mail
from django.conf import settings
from .models import User
from django.urls import reverse
import json

def sign_in(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")
        user = authenticate(request,email = email, password = password)
        remember = request.POST.get("remember")
        if user is not None:
            login(request,user)
            if remember:
                request.session.set_expiry(64800)
            else:
                request.session.set_expiry(0)
            return redirect("Dashboard:dashboard")
        return render(request,"Account/sign_in.html",{"error":"invalid email or passwrod"})
    return render(request,"Account/sign_in.html")

def sign_up(request):
    if request.method == "POST":
        fullname = request.POST.get("fullname")
        email = request.POST.get("email")
        password = request.POST.get("password")
        confirm = request.POST.get("confirmPassword")
        print(fullname," / ",email," / ",password," / ",confirm)
        if confirm != password:
            return render(request , "Account/sign_up.html",{"error" : "password don't match"})
        if User.objects.filter(email = email).exists():
            return render(request, "Account/sign_up.html", {"error": "Email already registered"})
        user = User.objects.create_user(email,password, full_name = fullname)
        user.save()
        login(request,user)
        return redirect("Dashboard:dashboard")
    return render(request,"Account/sign_up.html")

def sign_out(request):
    if request.method == "POST":
        logout(request)
        return redirect("Home:home")
    else:
        return redirect("Dashboard:dashboard")

def forgot_password(request):
    if request.method == "POST":
        email =request.POST.get("email")
        try:
            user = User.objects.get(email = email)
            uid = urlsafe_b64encode(force_bytes(user.pk)).decode("utf-8")
            token = default_token_generator.make_token(user)
            frontend_url = request.build_absolute_uri(reverse("Account:verify_token",kwargs = {"uid":uid,"token":token}))
            send_mail(
                'Reset Your Password',
                f'Click this secure link to reset your password: {frontend_url}',
                'noereset_passwrodlay@example.com',
                [user.email],
            )
            context = {
                "title" : "success message",
                "message" : "we sent a reset password link to your account click and reset your password. notice it maybe stuck in you spam"
            }
            print(frontend_url)
            return render(request,"Account/message.html",context)
        except User.DoesNotExist:
            context = {
                "title" : "user doensn't exist",
                "message" : "this email hasn't sign up "
            }
            render(request,"Account/message.html",context)
    else:
        return render(request,"Account/forgot_password.html")

def reset_password(request,uid,token):
    if request.method == "POST":
        try:
            user = User.objects.get(pk = uid)
            if default_token_generator.check_token(user,token):
                new_password = request.POST.get("password")
                user.set_password(new_password)
                login(request,user)
                return redirect("Dashboard:dashboard")
        except User.DoesNotExist:
            return render(request,"Account/message.html",{"title":"Mismatch","message" : "something goes wrong with your id"})
    else:
        context = {"uid" : uid ,"token" : token}
        return render(request,"Account/reset_password.html",context)

def verify_token(request,uid,token):
    try:
        uid = force_str(urlsafe_b64decode(uid))
        user = User.objects.get(pk = uid)
        if default_token_generator.check_token(user,token):
            return redirect("Account:reset_password",uid,token)
        else:
            return render(request,"Account/message.html",{"title":"expired link","message":"that link had expired request again."})
    except ValueError:
        return render(request,"Account/message.html",{"title":f"such email doesn't exist","message":"this email doesn't exist maybe your wrote wrong .\n try again}"})

