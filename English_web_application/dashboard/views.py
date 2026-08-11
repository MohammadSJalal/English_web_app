from django.contrib.auth.decorators import login_required
from django.shortcuts import render

# Create your views here.

@login_required
def dashboard(request):
    if request.method == "POST":
        pass
    context = {
        "full_name" : request.user.full_name,
    }
    return render(request,"Dashboard/dashboard.html",context)