import json
from django.shortcuts import render
from django.http import HttpResponseRedirect
from django.urls import reverse

# Create your views here.
from django.shortcuts import render, redirect
from django.http import HttpResponse, JsonResponse
from django.contrib import auth
from dotenv import load_dotenv
import pyrebase

# Firestore Database
import firebase_admin
from firebase_admin import credentials, firestore, initialize_app, storage
from firebase_admin import firestore

# Analysis Logistic Regression Random Forest
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score

import os
import datetime
import threading

# for view data
import csv
import requests
from io import StringIO
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

load_dotenv()
current_dir = os.path.dirname(os.path.abspath(__file__))
path_to_serviceAccountKey = os.path.join(current_dir, "serviceAccountKey.json")

cred = credentials.Certificate(path_to_serviceAccountKey)
if not firebase_admin._apps:
    firebase_admin.initialize_app(
        cred, {"storageBucket": os.getenv("FIREBASE_ADMIN_STORAGE_BUCKET")}
    )
    # initialize_app(cred, {'storageBucket':os.getenv("FIREBASE_ADMIN_STORAGE_BUCKET")})

# To preven access of home page
from django.contrib.auth.decorators import login_required
from .decorator import firebase_authenticated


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


def index(request):
    return render(request, "index.html")


def home(request):
    return render(request, "index.html")


@firebase_authenticated
def dashboard(request):
    uid = request.session.get("uid", None)
    user_info = request.session.get("user_info", None)
    return render(request, "UserDashboard.html", context=user_info)


def get_user_info(email):
    # Query Firestore for user document
    user_ref = db.collection("User_Details").where("email", "==", email).get()
    # Assuming there's only one document per user
    user_doc = user_ref[0].to_dict()
    return user_doc


def login(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")

        try:
            user = fauth.sign_in_with_email_and_password(email, password)
            global user_info
            user_info = get_user_info(email)
        except:
            message = "Invalid credentials,Please sign in again"
            return render(request, "login.html", {"message": message})

        session_id = user["idToken"]
        request.session["uid"] = str(session_id)
        request.session["user_info"] = user_info
        # return render(request,'UserDashboard.html',context=user_info)
        return redirect("dashboard")
    message1 = request.session.pop("message1", None)
    if message1:
        return render(request, "login.html", {"message1": message1})
    return render(request, "login.html")


@firebase_authenticated
def logout(request):

    auth.logout(request)
    request.session.flush()
    request.session.clear()
    return JsonResponse({"message": "Logged out successfully"})


def register(request):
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
            return render(request, "register.html", {"message": message})
        uid = user["localId"]
        data = {
            "uid": uid,
            "username": username,
            "email": email,
            "password": password,
            "status": 1,
        }
        db.collection("User_Details").document(username).set(data)
        message1 = "Thanks for signing up. Your account has been created."
        request.session["message1"] = message1
        return redirect("login")
    return render(request, "register.html")


@firebase_authenticated
def administration(request):
    user_info = request.session.get("user_info", None)
    user_info["active"] = "administration"
    return render(request, "Administration.html", context=user_info)


@firebase_authenticated
def reports(request):
    user_info = request.session.get("user_info", None)
    # Assuming 'Dataset_Details' is the collection name
    collection_ref = db.collection("Dataset_Details")
    # Constructing the query to get documents where 'username' field matches
    query = collection_ref.where("username", "==", user_info["username"])
    # Executing the query
    docs = query.stream()

    # Iterate over the documents
    count = 1
    # Extracting documents' data
    documents = []
    for doc in docs:
        document = doc.to_dict()
        document["srno"] = count
        documents.append(document)
        count += 1
        # Accessing data of each document
        # print(f"{doc.id} => {doc.to_dict()}")
    user_info["active"] = "reports"
    user_info["documents"] = documents
    return render(request, "Reports.html", context=user_info)


# File Uploding to firestore
# Define a global variable to store the upload thread
upload_thread = None
download_url = None


def upload_file(request):
    print("upload call")
    global upload_thread

    if request.method == "POST" and request.FILES.get("file"):
        myfile = request.FILES["file"]
        filename = myfile.name
        # Read file content into memory
        file_content = myfile.read()
        # Start the file upload process in a separate thread
        upload_thread = threading.Thread(
            target=upload_and_respond, args=(file_content, filename)
        )
        upload_thread.start()

        # Wait for the upload thread to complete
        upload_thread.join()

        return JsonResponse(
            {
                "success": True,
                "message": " uploaded successfully",
                "download_url": download_url,
            }
        )

    return JsonResponse(
        {"success": False, "message": "No file found or request method is not POST"}
    )


def upload_and_respond(file_content, filename):
    # Upload file content to storage
    upload_to_storage(file_content, filename)
    # You can perform any additional processing here if needed


def upload_to_storage(file_content, filename):
    global download_url
    # Upload file content to Firebase Storage
    bucket = storage.bucket()
    blob = bucket.blob(filename)
    blob.upload_from_string(file_content)
    # Get download URL of uploaded file (with a far future expiration)
    expiration = datetime.datetime.utcnow() + datetime.timedelta(days=365)
    download_url = blob.generate_signed_url(expiration=expiration)


def cancel_upload(request):
    global upload_thread

    if upload_thread and upload_thread.is_alive():
        upload_thread.join(timeout=0)  # Wait for the thread to finish (optional)
        upload_thread = None  # Reset the global upload_thread variable

        return JsonResponse({"success": True, "message": "Upload cancelled"})

    return JsonResponse({"success": False, "message": "No active upload to cancel"})


# Upload dataset info
def upload_dataset(request):
    uid = request.session.get("uid", None)
    user_info = request.session.get("user_info", None)

    datasetName = request.POST.get("datasetname")
    description = request.POST.get("description")
    file_url = request.POST.get("dawonloadUrl")
    filename = request.POST.get("ofilename")
    datasetinfo = {
        "username": user_info["username"],
        "file_name": filename,
        "desc": description,
        "download_url": file_url,
        "dataset_name": datasetName,
    }
    db.collection("User_Details").document(user_info["username"]).update(
        {filename: filename}
    )
    db.collection("Dataset_Details").document(filename).set(datasetinfo)
    return redirect("reports")


# view data
def view_data(request):
    fileurl = request.POST.get("FileUrl")
    # Fetch CSV data from URL
    response = requests.get(fileurl)
    data = response.text

    # Parse CSV data
    csv_data = csv.reader(StringIO(data))
    headers = next(csv_data)  # Extract headers
    # Extract only the first 100 rows
    rows = []
    for _ in range(100):
        try:
            row = next(csv_data)
            rows.append(row)
        except StopIteration:
            break  # Extract rows

    # print(len(rows))
    # Pass data to template for rendering
    return render(
        request,
        "viewData.html",
        {"headers": headers, "rows": rows, "active": "reports"},
    )


# Delete File from Storage
def delete_File(request):
    user_info = request.session.get("user_info", None)
    fileUrl = request.POST.get("FileUrl")
    fileName = request.POST.get("FileName")
    try:
        bucket = storage.bucket()
        blob = bucket.blob(fileName)
        blob.delete()
        splitedFilename = fileName.split(".csv")
        db.collection("Dataset_Details").document(fileName).delete()
        db.collection("User_Details").document(user_info["username"]).update(
            {splitedFilename[0]: firestore.DELETE_FIELD}
        )

        return redirect("reports")
    except Exception as e:
        return redirect("reports")


def analysis(request):
    user_info = request.session.get("user_info", None)
    username = user_info["username"]
    FileUrl = request.POST.get("FileUrl")
    # loading the dataset to a pandas DataFrame
    credit_card_data = pd.read_csv(FileUrl)
    # Count number of records present
    num_records = credit_card_data.shape[0]
    # First 5 rows of the dataset
    first5row = credit_card_data.head().to_html(
        classes="table table-striped", index=False
    )
    RandomRecords = credit_card_data.sample(n=5).to_html(
        classes="table table-striped", index=False
    )
    meantransaction = credit_card_data.groupby("Class").mean()

    # Convert the DataFrame to a dictionary
    meantransaction_dict = meantransaction.to_dict()

    # Extract keys and transaction data from the meantransaction_dict
    keys = []
    # Assuming you have only two transactions in the data
    transaction_F_data = []
    transaction_L_data = []
    for key, val in meantransaction_dict.items():
        keys.append(key)
        transaction_L_data.append(val[0])
        transaction_F_data.append(val[1])

    # Statistical measure
    Statisticalmeasure = credit_card_data["Class"].value_counts()
    # dataset informations
    # datasetinfo=credit_card_data.info()
    # Observing Statistical Distribution of Datasets
    datasetinfo_stat = credit_card_data.describe().to_html(
        classes="table table-striped", index=True
    )
    # Checking the number of missing values in each column
    nullvalues = credit_card_data.isnull().values.any()
    # Separating the data for analysis
    legit = credit_card_data[credit_card_data.Class == 0]
    fraud = credit_card_data[credit_card_data.Class == 1]
    # Extract amounts for legitimate transactions (Class 0)
    legit_amounts = legit["Amount"].tolist()

    # Extract amounts for fraudulent transactions (Class 1)
    fraud_amounts = fraud["Amount"].tolist()

    lshape = legit.shape
    Fshape = fraud.shape
    # counts of fraud and legit transactions
    legit_amount_summary = legit["Amount"].describe()
    legitcount = legit_amount_summary["count"]
    fraud_amount_summary = fraud["Amount"].describe()
    fraudcount = fraud_amount_summary["count"]
    import json

    legit_amount_summary_dict = legit_amount_summary.to_dict()
    legit_amount_summary_json = json.dumps(legit_amount_summary_dict)
    fraud_amount_summary_dict = fraud_amount_summary.to_dict()
    fraud_amount_summary_json = json.dumps(fraud_amount_summary_dict)
    # Iterate over the legit_amount_summary_dict and display each element in a paragraph
    legit_paragraphs = "\n".join(
        [
            f'<a href="#" class="list-group-item list-group-item-action"><strong>{key}</strong>: <span class="ml-2">{value}</span></a>'
            for key, value in legit_amount_summary_dict.items()
        ]
    )

    # Iterate over the fraud_amount_summary_dict and display each element in a paragraph
    fraud_paragraphs = "\n".join(
        [
            f'<a href="#" class="list-group-item list-group-item-action"><strong>{key}</strong>: <span class="ml-2">{value}</span></a>'
            for key, value in fraud_amount_summary_dict.items()
        ]
    )
    # Percentage of fraud and legit transaction
    fraud_frc = len(fraud) / float(len(credit_card_data))
    legit_frc = len(legit) / float(len(credit_card_data))
    # Percentage of fraud and legit transactions
    fraud_percentage = fraud_frc * 100
    legit_percentage = legit_frc * 100
    # Alternatively, if you want to assign them to variables
    fraud_percentage_variable = "{:.2f}".format(fraud_percentage)
    legit_percentage_variable = "{:.2f}".format(legit_percentage)
    datasetInfo = {
        "num_records": num_records,
        "legitDshape": lshape,
        "FraudDshape": Fshape,
        "uniquetarget": "class[0 1]",
        "NullValue": nullvalues,
        "percentageNT": legit_percentage_variable,
        "percentageFT": fraud_percentage_variable,
        "countNT": legitcount,
        "countFT": fraudcount,
        "first5row": first5row,
        "RandomRecords": RandomRecords,
        "chart": "chart",
    }
    return render(
        request,
        "Analysis.html",
        {
            "datasetInfo": datasetInfo,
            "keys": keys,
            "transaction_F_data": transaction_F_data,
            "transaction_L_data": transaction_L_data,
            "legit_amounts": legit_amounts,
            "fraud_amounts": fraud_amounts,
            "legit_amount_summary_json": legit_amount_summary_json,
            "fraud_amount_summary_json": fraud_amount_summary_json,
            "legit_paragraphs": legit_paragraphs,
            "fraud_paragraphs": fraud_paragraphs,
            "dataset_info_stat": datasetinfo_stat,
            "username": username,
            "active": "reports",
        },
    )


def calculate_accuracy(y_true, y_pred):
    # Ensure that y_true and y_pred are numpy arrays
    y_true = np.array(y_true)
    y_pred = np.array(y_pred)
    # Calculate accuracy
    accuracy = np.mean(y_true == y_pred)
    return accuracy


def Logistics_Regression_Model(df):
    # Splitting the data into Features & Targets
    X = df.drop(columns="Class", axis=1)
    Y = df["Class"]
    # Split the data into Training data & Testing Data
    X_train, X_test, Y_train, Y_test = train_test_split(
        X, Y, test_size=0.2, stratify=Y, random_state=42
    )
    # Model Training Logistic Regression
    model = LogisticRegression(max_iter=1000)
    # X_train- features of data
    # Y_train -labels- 0 Or 1
    # training the logistic Regression Model with Training Data
    model.fit(X_train, Y_train)
    # Model Evaluation Accuracy Score
    # accuracy on training data
    X_train_prediction = model.predict(X_train)
    training_data_accuracy = accuracy_score(X_train_prediction, Y_train)
    # Convert accuracy score to percentage
    training_data_accuracy_percentage = training_data_accuracy * 100
    # print("Accuracy on Training data: {:.2f}%".format(training_data_accuracy_percentage))
    # accuracy on test data
    X_test_prediction = model.predict(X_test)
    test_data_accuracy = accuracy_score(X_test_prediction, Y_test)
    # Convert accuracy score to percentage
    test_data_accuracy_percentage = test_data_accuracy * 100
    # print("Accuracy on Test data: {:.2f}%".format(test_data_accuracy_percentage))
    return training_data_accuracy_percentage, test_data_accuracy_percentage


def Random_Forest_Model(main_df):
    # Droping Time Attribute
    main_df.drop("Time", axis=1, inplace=True)
    # Now , X and y are dependent and independent features extracted from our normal datasets
    X = main_df.drop("Class", axis=1)
    Y = main_df["Class"]
    np.random.seed(42)
    X_train, X_test, Y_train, Y_test = train_test_split(X, Y, test_size=0.2)
    rf = RandomForestClassifier()
    rf.fit(X_train, Y_train)
    X_train_prediction = rf.predict(X_train)
    training_data_accuracy = accuracy_score(X_train_prediction, Y_train)
    # Convert accuracy score to percentage
    training_data_accuracy_percentageRF = training_data_accuracy * 100
    # print("Accuracy on Training dataRF: {:.2f}%".format(training_data_accuracy_percentageRF))
    # accuracy on test data
    X_test_prediction = rf.predict(X_test)
    test_data_accuracy = accuracy_score(X_test_prediction, Y_test)
    # Convert accuracy score to percentage
    test_data_accuracy_percentageRF = test_data_accuracy * 100
    # print("Accuracy on Test dataRF: {:.2f}%".format(test_data_accuracy_percentageRF))
    return training_data_accuracy_percentageRF, test_data_accuracy_percentageRF


def prediction(request):
    user_info = request.session.get("user_info", None)
    username = user_info["username"]
    FileUrl = request.POST.get("FileUrl")
    ViewScore = request.POST.get("ViewScore")

    # Fetch CSV data from URL
    credit_card_data = pd.read_csv(FileUrl)
    response = requests.get(FileUrl)
    data = response.text

    # Parse CSV data
    csv_data = csv.reader(StringIO(data))
    headers = next(csv_data)
    # Extract headers
    # Extract only the first 100 rows
    rows = []
    index = 0
    while True:
        try:
            row = next(csv_data)
            rows.append((index, row))
            index += 1
        except StopIteration:
            break
    # accuracy score calculation
    filedata = {"headers": headers, "rows": rows}
    if ViewScore:
        training_data_accuracy_percentageRF, test_data_accuracy_percentageRF = (
            Random_Forest_Model(credit_card_data)
        )
        training_data_accuracy_percentage, test_data_accuracy_percentage = (
            Logistics_Regression_Model(credit_card_data)
        )
        filedata["lg_train_acc"] = training_data_accuracy_percentage
        filedata["lg_test_acc"] = test_data_accuracy_percentage
        filedata["RF_train_acc"] = training_data_accuracy_percentageRF
        filedata["RF_test_acc"] = test_data_accuracy_percentageRF
        filedata["ViewScore"] = ViewScore
    return render(
        request,
        "Prediction.html",
        {
            "username": username,
            "active": "reports",
            "filedata": filedata,
            "FileUrl": FileUrl,
        },
    )
