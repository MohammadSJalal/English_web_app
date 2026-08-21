from django.shortcuts import render


class Lessons:
    def lesson_page(self,request):
        return render(request,"Lesson/lesson.html")


lessons = Lessons()
