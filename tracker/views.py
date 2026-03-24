from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Count
from datetime import date, timedelta
import calendar

from .models import TeacherProfile, Student, TeacherStudentMap, Attendance


def home(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return redirect('login')


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('dashboard')
        else:
            messages.error(request, 'Incorrect username or password.')

    return render(request, 'tracker/login.html')


@login_required
def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def dashboard(request):
    user = request.user
    is_admin = user.is_staff or user.is_superuser

    if is_admin:
        total_teachers = User.objects.filter(is_staff=False, is_superuser=False).count()
        total_students = Student.objects.count()
        today_present = Attendance.objects.filter(date=date.today(), status='Present').count()
        today_absent = Attendance.objects.filter(date=date.today(), status='Absent').count()
        recent_attendance = Attendance.objects.select_related('student', 'marked_by').order_by('-date', '-id')[:10]
        context = {
            'is_admin': True,
            'total_teachers': total_teachers,
            'total_students': total_students,
            'today_present': today_present,
            'today_absent': today_absent,
            'recent_attendance': recent_attendance,
            'today': date.today(),
        }
    else:
        my_students = Student.objects.filter(teacherstudentmap__teacher=user)
        today_marked = Attendance.objects.filter(
            date=date.today(), marked_by=user
        ).count()
        total_my_students = my_students.count()
        context = {
            'is_admin': False,
            'my_students': my_students[:5],
            'total_my_students': total_my_students,
            'today_marked': today_marked,
            'today': date.today(),
        }

    return render(request, 'tracker/dashboard.html', context)


# ---- TEACHER MANAGEMENT ----

def admin_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not (request.user.is_staff or request.user.is_superuser):
            messages.error(request, 'Access denied. Admin only.')
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return login_required(wrapper)


@admin_required
def teacher_list(request):
    search = request.GET.get('search', '')
    teachers = User.objects.filter(is_staff=False, is_superuser=False).select_related('teacher_profile')
    if search:
        teachers = teachers.filter(
            Q(username__icontains=search) |
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(email__icontains=search)
        )
    paginator = Paginator(teachers.order_by('username'), 10)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'tracker/teacher_list.html', {'page_obj': page, 'search': search})


@admin_required
def teacher_add(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        phone = request.POST.get('phone', '').strip()
        subject = request.POST.get('subject', '').strip()

        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken.')
        elif len(password) < 6:
            messages.error(request, 'Password must be at least 6 characters.')
        else:
            user = User.objects.create_user(
                username=username, password=password,
                first_name=first_name, last_name=last_name, email=email
            )
            TeacherProfile.objects.create(user=user, phone=phone, subject=subject)
            messages.success(request, f'Teacher "{username}" added successfully.')
            return redirect('teacher_list')

    return render(request, 'tracker/teacher_form.html', {'action': 'Add'})


@admin_required
def teacher_edit(request, pk):
    teacher = get_object_or_404(User, pk=pk, is_staff=False, is_superuser=False)
    profile, _ = TeacherProfile.objects.get_or_create(user=teacher)

    if request.method == 'POST':
        teacher.first_name = request.POST.get('first_name', '').strip()
        teacher.last_name = request.POST.get('last_name', '').strip()
        teacher.email = request.POST.get('email', '').strip()
        new_password = request.POST.get('password', '').strip()
        if new_password:
            if len(new_password) < 6:
                messages.error(request, 'Password must be at least 6 characters.')
                return render(request, 'tracker/teacher_form.html', {'action': 'Edit', 'teacher': teacher, 'profile': profile})
            teacher.set_password(new_password)
        teacher.save()
        profile.phone = request.POST.get('phone', '').strip()
        profile.subject = request.POST.get('subject', '').strip()
        profile.save()
        messages.success(request, 'Teacher updated.')
        return redirect('teacher_list')

    return render(request, 'tracker/teacher_form.html', {'action': 'Edit', 'teacher': teacher, 'profile': profile})


@admin_required
def teacher_delete(request, pk):
    teacher = get_object_or_404(User, pk=pk, is_staff=False, is_superuser=False)
    if request.method == 'POST':
        name = teacher.username
        teacher.delete()
        messages.success(request, f'Teacher "{name}" deleted.')
        return redirect('teacher_list')
    return render(request, 'tracker/confirm_delete.html', {'object': teacher, 'type': 'Teacher'})


# ---- STUDENT MANAGEMENT ----

@admin_required
def student_list(request):
    search = request.GET.get('search', '')
    class_filter = request.GET.get('class_filter', '')
    students = Student.objects.all()
    if search:
        students = students.filter(
            Q(name__icontains=search) |
            Q(roll_number__icontains=search) |
            Q(email__icontains=search)
        )
    if class_filter:
        students = students.filter(student_class=class_filter)

    classes = Student.objects.values_list('student_class', flat=True).distinct().order_by('student_class')
    paginator = Paginator(students, 10)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'tracker/student_list.html', {
        'page_obj': page, 'search': search,
        'class_filter': class_filter, 'classes': classes
    })


@admin_required
def student_add(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        roll_number = request.POST.get('roll_number', '').strip()
        student_class = request.POST.get('student_class', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()

        if Student.objects.filter(roll_number=roll_number).exists():
            messages.error(request, 'Roll number already exists.')
        else:
            Student.objects.create(
                name=name, roll_number=roll_number,
                student_class=student_class, email=email, phone=phone
            )
            messages.success(request, f'Student "{name}" added.')
            return redirect('student_list')

    return render(request, 'tracker/student_form.html', {'action': 'Add'})


@admin_required
def student_edit(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        student.name = request.POST.get('name', '').strip()
        roll_number = request.POST.get('roll_number', '').strip()
        if Student.objects.filter(roll_number=roll_number).exclude(pk=pk).exists():
            messages.error(request, 'Roll number already exists.')
            return render(request, 'tracker/student_form.html', {'action': 'Edit', 'student': student})
        student.roll_number = roll_number
        student.student_class = request.POST.get('student_class', '').strip()
        student.email = request.POST.get('email', '').strip()
        student.phone = request.POST.get('phone', '').strip()
        student.save()
        messages.success(request, 'Student updated.')
        return redirect('student_list')

    return render(request, 'tracker/student_form.html', {'action': 'Edit', 'student': student})


@admin_required
def student_delete(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        name = student.name
        student.delete()
        messages.success(request, f'Student "{name}" deleted.')
        return redirect('student_list')
    return render(request, 'tracker/confirm_delete.html', {'object': student, 'type': 'Student'})


@admin_required
def assign_students(request):
    teachers = User.objects.filter(is_staff=False, is_superuser=False).order_by('username')
    students = Student.objects.all().order_by('student_class', 'name')
    selected_teacher_id = request.GET.get('teacher_id') or request.POST.get('teacher_id')
    selected_teacher = None
    assigned_ids = []

    if selected_teacher_id:
        selected_teacher = get_object_or_404(User, pk=selected_teacher_id)
        assigned_ids = list(TeacherStudentMap.objects.filter(teacher=selected_teacher).values_list('student_id', flat=True))

    if request.method == 'POST' and selected_teacher:
        new_ids = list(map(int, request.POST.getlist('students')))
        # Remove old, add new
        TeacherStudentMap.objects.filter(teacher=selected_teacher).delete()
        for sid in new_ids:
            TeacherStudentMap.objects.create(teacher=selected_teacher, student_id=sid)
        messages.success(request, f'Students assigned to {selected_teacher.username}.')
        return redirect(f'/students/assign/?teacher_id={selected_teacher_id}')

    return render(request, 'tracker/assign_students.html', {
        'teachers': teachers,
        'students': students,
        'selected_teacher': selected_teacher,
        'assigned_ids': assigned_ids,
    })


# ---- ATTENDANCE ----

@login_required
def mark_attendance(request):
    user = request.user
    is_admin = user.is_staff or user.is_superuser

    selected_date_str = request.GET.get('date', str(date.today()))
    class_filter = request.GET.get('class_filter', '')

    try:
        selected_date = date.fromisoformat(selected_date_str)
    except ValueError:
        selected_date = date.today()

    if is_admin:
        students = Student.objects.all()
    else:
        students = Student.objects.filter(teacherstudentmap__teacher=user)

    if class_filter:
        students = students.filter(student_class=class_filter)

    students = students.order_by('student_class', 'name')

    # Existing attendance for this date
    existing = {a.student_id: a.status for a in Attendance.objects.filter(date=selected_date, student__in=students)}
    classes = Student.objects.values_list('student_class', flat=True).distinct().order_by('student_class')

    student_data = [{'student': s, 'status': existing.get(s.id, '')} for s in students]

    return render(request, 'tracker/mark_attendance.html', {
        'student_data': student_data,
        'selected_date': selected_date,
        'class_filter': class_filter,
        'classes': classes,
    })


@login_required
def save_attendance(request):
    if request.method != 'POST':
        return redirect('mark_attendance')

    user = request.user
    is_admin = user.is_staff or user.is_superuser
    selected_date_str = request.POST.get('date')

    try:
        selected_date = date.fromisoformat(selected_date_str)
    except (ValueError, TypeError):
        messages.error(request, 'Invalid date.')
        return redirect('mark_attendance')

    if is_admin:
        allowed_student_ids = set(Student.objects.values_list('id', flat=True))
    else:
        allowed_student_ids = set(TeacherStudentMap.objects.filter(teacher=user).values_list('student_id', flat=True))

    saved = 0
    for key, value in request.POST.items():
        if key.startswith('status_'):
            try:
                student_id = int(key.split('_')[1])
            except (ValueError, IndexError):
                continue
            if student_id not in allowed_student_ids:
                continue
            if value not in ('Present', 'Absent'):
                continue
            Attendance.objects.update_or_create(
                student_id=student_id, date=selected_date,
                defaults={'status': value, 'marked_by': user}
            )
            saved += 1

    messages.success(request, f'Attendance saved for {saved} student(s).')
    return redirect(f'/attendance/mark/?date={selected_date}')


# ---- REPORTS ----

@login_required
def reports(request):
    user = request.user
    is_admin = user.is_staff or user.is_superuser

    search = request.GET.get('search', '')
    class_filter = request.GET.get('class_filter', '')
    month_str = request.GET.get('month', '')

    if is_admin:
        students = Student.objects.all()
    else:
        students = Student.objects.filter(teacherstudentmap__teacher=user)

    if search:
        students = students.filter(Q(name__icontains=search) | Q(roll_number__icontains=search))
    if class_filter:
        students = students.filter(student_class=class_filter)

    # Month filter
    today = date.today()
    if month_str:
        try:
            year, month = map(int, month_str.split('-'))
        except ValueError:
            year, month = today.year, today.month
    else:
        year, month = today.year, today.month

    _, days_in_month = calendar.monthrange(year, month)
    start = date(year, month, 1)
    end = date(year, month, days_in_month)

    classes = Student.objects.values_list('student_class', flat=True).distinct().order_by('student_class')

    paginator = Paginator(students.order_by('student_class', 'name'), 10)
    page = paginator.get_page(request.GET.get('page'))

    # Build summary for each student
    student_summaries = []
    for s in page:
        records = Attendance.objects.filter(student=s, date__gte=start, date__lte=end)
        present = records.filter(status='Present').count()
        absent = records.filter(status='Absent').count()
        total = present + absent
        pct = round((present / total) * 100) if total > 0 else 0
        student_summaries.append({'student': s, 'present': present, 'absent': absent, 'total': total, 'pct': pct})

    return render(request, 'tracker/reports.html', {
        'student_summaries': student_summaries,
        'page_obj': page,
        'search': search,
        'class_filter': class_filter,
        'classes': classes,
        'month': f'{year}-{month:02d}',
        'month_label': date(year, month, 1).strftime('%B %Y'),
        'is_admin': is_admin,
    })


@login_required
def student_report(request, student_id):
    user = request.user
    is_admin = user.is_staff or user.is_superuser
    student = get_object_or_404(Student, pk=student_id)

    if not is_admin:
        if not TeacherStudentMap.objects.filter(teacher=user, student=student).exists():
            messages.error(request, 'Access denied.')
            return redirect('reports')

    month_str = request.GET.get('month', '')
    today = date.today()
    if month_str:
        try:
            year, month = map(int, month_str.split('-'))
        except ValueError:
            year, month = today.year, today.month
    else:
        year, month = today.year, today.month

    _, days_in_month = calendar.monthrange(year, month)
    start = date(year, month, 1)
    end = date(year, month, days_in_month)

    records = Attendance.objects.filter(student=student, date__gte=start, date__lte=end).order_by('date')
    present = records.filter(status='Present').count()
    absent = records.filter(status='Absent').count()
    total = present + absent
    pct = round((present / total) * 100) if total > 0 else 0

    return render(request, 'tracker/student_report.html', {
        'student': student,
        'records': records,
        'present': present,
        'absent': absent,
        'total': total,
        'pct': pct,
        'month': f'{year}-{month:02d}',
        'month_label': date(year, month, 1).strftime('%B %Y'),
    })