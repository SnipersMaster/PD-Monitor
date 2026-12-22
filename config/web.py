"""What the web pages of doctors and administrators share."""

from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils.translation import gettext as _

from accounts.services import count_up, mfa_required
from audit.log import client_ip, record

from .errors import Problem


def context(request):
    user = getattr(request, "user", None)
    unread = 0
    if user and user.is_authenticated and user.role == "doctor":
        unread = user.notifications.filter(read_at=None).count()
    return {"unread": unread, "test_page": settings.TEST_PAGE}


def role_required(*roles):
    """Signed in, with one of these roles, and with two-step sign-in where the role needs it."""

    def decorate(view):
        @wraps(view)
        @login_required
        def checked(request, *args, **kwargs):
            if request.user.role not in roles:
                record("page_open", request, outcome="denied", page=request.resolver_match.view_name)
                return redirect("home")
            if mfa_required(request.user) and not request.user.mfa_enabled:
                return redirect("mfa")
            return view(request, *args, **kwargs)

        return checked

    return decorate


def limited(view):
    """At most 30 form posts a minute from one address, for pages open to everyone."""

    @wraps(view)
    def checked(request, *args, **kwargs):
        if request.method == "POST" and count_up(f"web:{client_ip(request)}", 60) > 30:
            return HttpResponse(_("Too many tries. Wait a minute."), status=429, content_type="text/plain; charset=utf-8")
        return view(request, *args, **kwargs)

    return checked


def tried(request, action, /, *args, form=None, success="", **kwargs):
    """Run a service. A refusal is shown on the form, or at the top of the page. Returns whether it worked."""
    try:
        action(*args, **kwargs)
    except Problem as problem:
        if form is not None:
            form.add_error(None, str(problem.detail))
        else:
            messages.error(request, str(problem.detail))
        return False
    if success:
        messages.success(request, success)
    return True


def submitted(form_class, request, name=None, **kwargs):
    """The form with the sent data when this form was sent, otherwise empty. Pages with several forms
    tell them apart by the name of the button (`do`)."""
    if request.method == "POST" and (name is None or request.POST.get("do") == name):
        return form_class(request.POST, request.FILES, **kwargs)
    return form_class(**kwargs)
