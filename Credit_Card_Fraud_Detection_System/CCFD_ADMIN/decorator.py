from django.shortcuts import redirect
from django.urls import reverse
from functools import wraps

def firebase_authenticated(view_func):
    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        uid = request.session.get('uid', None)
        # if not request.user.is_authenticated:
        if not uid:
            # Redirect to the login page or any other page
            return redirect(reverse('signin'))  # Adjust 'login' to your login URL
        return view_func(request, *args, **kwargs)
        
    return wrapped_view
