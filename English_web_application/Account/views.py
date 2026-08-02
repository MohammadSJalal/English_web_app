from django.shortcuts import render,redirect
from django.contrib.auth import login , authenticate
from .models import User
# Create your views here.
#views.py inside Account
def sign_in(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")
        user = authenticate(request,email = email, password = password)
        if user is not None:
            login(request,user)
            return redirect("Account:dashboard")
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
            print("passwords don't match")
            return render(request , "Account/sign_up.html",{"error" : "password don't match"})

        if User.objects.filter(email = email).exists():
            print("user already exists")
            return render(request, "Account/sign_up.html", {"error": "Email already registered"})
        print("we've done")
        user = User.objects.create_user(email,password, full_name = fullname)
        user.save()
        login(request,user)
        return redirect("Account:dashboard")
    return render(request,"Account/sign_up.html")

def forgot_password(request):
    if request.method == "POST":
        email = request.POST['email']
        print(email)
    return render(request,"Account/forgot_password.html")

def dashboard(request):
    return render(request,"Account/dashboard.html")