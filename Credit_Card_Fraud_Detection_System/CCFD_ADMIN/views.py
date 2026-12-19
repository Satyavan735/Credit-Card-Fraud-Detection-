from django.shortcuts import render, redirect
import pyrebase
import json
import os
from dotenv import load_dotenv
from django.contrib import auth
from .decorator import firebase_authenticated
from django.http import HttpResponse, JsonResponse

# Firestore Database
import firebase_admin
from firebase_admin import credentials, firestore, initialize_app, storage
from firebase_admin import firestore
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

load_dotenv()

current_dir = os.path.dirname(os.path.abspath(__file__))
path_to_serviceAccountKey = os.path.join(current_dir, "serviceAccountKey.json")

cred = credentials.Certificate(path_to_serviceAccountKey)
if not firebase_admin._apps:
    firebase_admin.initialize_app(
        cred, {"storageBucket": os.getenv("FIREBASE_ADMIN_STORAGE_BUCKET")}
    )
    # initialize_app(cred, {'storageBucket': os.getenv("FIREBASE_ADMIN_STORAGE_BUCKET")})

# Create your views here.
# For Firebase JS SDK v7.20.0 and later, measurementId is optional
firebaseConfig = {
    "apiKey": os.getenv("FIREBASE_API_KEY"),
    "authDomain": os.getenv("FIREBASE_AUTH_DOMAIN"),
    "databaseURL": os.getenv("FIREBASE_DATABASE_URL"),
    "projectId": os.getenv("FIREBASE_PROJECT_ID"),
    "storageBucket": os.getenv("FIREBASE_STORAGE_BUCKET"),
    "messagingSenderId": os.getenv("FIREBASE_MESSAGING_SENDER_ID"),
    "appId": os.getenv("FIREBASE_APP_ID"),
    "measurementId": os.getenv("FIREBASE_MEASUREMENT_ID"),
}

firebase = pyrebase.initialize_app(firebaseConfig)
fauth = firebase.auth()
database = firebase.database()

db = firestore.client()


def get_user_info(email):
    # Query Firestore for user document
    user_ref = db.collection("Admin_Details").where("email", "==", email).get()
    # Assuming there's only one document per user
    user_doc = user_ref[0].to_dict()
    return user_doc


@firebase_authenticated
def logout1(request):
    auth.logout(request)
    request.session.flush()
    request.session.clear()
    return redirect("signin")


def admin_sign_in(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")
        try:
            user = fauth.sign_in_with_email_and_password(email, password)
            global user_info
            user_info = get_user_info(email)
        except:
            message = "Invalid credentials,Please sign in again"
            return render(request, "admin_signin.html", {"message": message})

        session_id = user["idToken"]
        request.session["uid"] = str(session_id)
        request.session["user_info"] = user_info
        # return render(request,'UserDashboard.html',context=user_info)
        return redirect("admindashboard")
    return render(request, "admin_signin.html")


user_details_ref = db.collection("User_Details")
Dataset_Details_ref = db.collection("Dataset_Details")

# Retrieve all documents (users) from the collection
users1 = user_details_ref.stream()
datasetsval = Dataset_Details_ref.stream()
# Initialize a counter
num_users = 0
users_details = []
# Iterate through the generator and increment the counter
for user in users1:
    num_users += 1
    user_dict = user.to_dict()
    user_details = {
        "email": user_dict.get("email"),
        "username": user_dict.get("username"),
        "uid": user_dict.get("uid"),
    }
    users_details.append(user_details)
# Initialize a counter
num_datasets = 0
datasets = []

# Iterate through the generator and increment the counter
for dataset in datasetsval:
    num_datasets += 1
    datasets.append(dataset.to_dict())


@firebase_authenticated
def dashboard(request):
    uid = request.session.get("uid", None)
    user_info = request.session.get("user_info", None)
    user_info["num_users"] = num_users
    user_info["num_datasets"] = num_datasets
    user_info["datasets"] = datasets
    return render(request, "admin_dashboard.html", context=user_info)


def profile(request):
    uid = request.session.get("uid", None)
    user_info = request.session.get("user_info", None)
    return render(request, "admin_profile.html", context=user_info)


def users(request):
    uid = request.session.get("uid", None)
    user_info = request.session.get("user_info", None)
    return render(
        request,
        "admin_users.html",
        {
            "username": user_info["username"],
            "num_users": num_users,
            "num_datasets": num_datasets,
            "users": users_details,
        },
    )


def signup(request):
    if request.method == "POST":
        username = request.POST.get("username")
        email = request.POST.get("email")
        password = request.POST.get("password")
        try:
            user = fauth.create_user_with_email_and_password(email, password)
        except Exception as e:
            message = ""
            try:
                error_data = json.loads(e.args[1])
                error_code = error_data["error"]["code"]
                error_message = error_data["error"]["message"]
                print(error_code, "\n", error_message)
                if error_message == "EMAIL_EXISTS":
                    message = "The email is already in use"
                else:
                    message = error_message
            except (json.JSONDecodeError, KeyError):
                # Handle invalid JSON response or missing fields
                message = "Unable to create account try again"
            return render(request, "admin_signup.html", {"message": message})
        uid = user["localId"]
        data = {
            "uid": uid,
            "username": username,
            "email": email,
            "password": password,
            "status": 1,
        }
        db.collection("Admin_Details").document(username).set(data)
        return redirect("signin")
    return render(request, "admin_signup.html")
