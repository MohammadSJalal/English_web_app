from django.contrib import admin
from .models import Activity, UserProfile, UserSettings

admin.site.register(UserProfile)
admin.site.register(Activity)
admin.site.register(UserSettings)