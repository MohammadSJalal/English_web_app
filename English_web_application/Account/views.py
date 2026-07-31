from django.shortcuts import render

# Create your views here.
#views.py inside Account
def sign_in(request):
    if request.method == "POST":
        username = request.POST['email']
        password = request.POST['password']
        print(username, password)
    return render(request,"Account/sign_in.html")

def sign_up(request):
    return render(request,"Account/sign_up.html")

def forgot_password(request):
    if request.method == "POST":
        email = request.POST['email']
        print(email)
    return render(request,"Account/forgot_password.html")