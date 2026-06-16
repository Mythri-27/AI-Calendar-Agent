from asyncio import tools
import os
import json
from dotenv import load_dotenv
import google.generativeai as genai
from pydantic import BaseModel
from typing import List, Optional

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

import datetime
import dateparser
from datetime import timedelta

import os.path
import pickle

# Load environment variables
load_dotenv()

# Configure Gemini
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

# Load model
model = genai.GenerativeModel("gemini-2.5-flash")
SCOPES = ["https://www.googleapis.com/auth/calendar"]

class RequestType(BaseModel): # classifies the type of request
    action: str

class CalendarEvent(BaseModel): #validates the response and structures to a calendar event
    title: Optional[str] = None
    date: Optional[str] = None
    time: Optional[str] = None
    time: str
    duration_minutes: int
    participants: Optional[List[str]] = []


def authenticate_google_calendar():

    creds = None

    if os.path.exists("token.pkl"):
        with open("token.pkl", "rb") as token:
            creds = pickle.load(token)

    if not creds or not creds.valid:

        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                "credentials.json",
                SCOPES
            )

            creds = flow.run_local_server(port=0)

        with open("token.pkl", "wb") as token:
            pickle.dump(creds, token)

    service = build("calendar", "v3", credentials=creds)

    return service

def create_event(event):

    service = authenticate_google_calendar()

    datetime_text = f"{event.date} {event.time}"

    start_dt = dateparser.parse(datetime_text)

    if not start_dt:
        print("Could not understand date/time.")
        return

    end_dt = start_dt + timedelta(
        minutes=event.duration_minutes
    )

    calendar_event = {
        "summary": event.title,

        "start": {
            "dateTime": start_dt.isoformat(),
            "timeZone": "Asia/Kolkata",
        },

        "end": {
            "dateTime": end_dt.isoformat(),
            "timeZone": "Asia/Kolkata",
        },

        "attendees": [
            {
                "email": f"{p}@example.com"
            }
            for p in event.participants
        ],
    }

    created_event = service.events().insert(
        calendarId="primary",
        body=calendar_event
    ).execute()

    print("\nEvent Created Successfully!")
    print(created_event.get("htmlLink"))
def update_event():
    print("\nUpdating event...")

def delete_event():
    print("\nDeleting event...")

def read_events():
    print("\nFetching events...")

tools = {
    "create": create_event,
    "update": update_event,
    "delete": delete_event,
    "read": read_events
}



user_input = input("Enter your calendar request here, e.g., 'Schedule a meeting with John and Jane on September 30th at 3 PM.': ")



check_prompt = f"""
Classify the calendar request.

Possible actions:
- create
- update
- delete
- read
- invalid

Sentence:
{user_input}

Return ONLY valid JSON:

{{
    "action": "create"
}}
"""
response = model.generate_content(check_prompt) #type response

cleaned_response = (
    response.text
    .strip()
    .replace("```json", "")
    .replace("```", "")
)
request_dict = json.loads(cleaned_response) #req type dict
request = RequestType(**request_dict) #type request

if request.action == "invalid":
    print("""
    This doesn't seem like a calendar-related request.

    Try:
    - Schedule a meeting tomorrow at 3 PM
    - Move my dentist appointment to Friday
    - Delete my 5 PM event
    """)

elif request.action == "create":

    prompt = f"""
    Extract the calendar event information.

    Sentence:
    {user_input}

    Return ONLY valid JSON:

    {{
    "title": "...",
    "date": "...",
    "time": "...",
    "duration_minutes": 60,
    "participants": ["...", "..."]
    }}
    """

    response = model.generate_content(prompt)

    cleaned_response = (
        response.text
        .strip()
        .replace("```json", "")
        .replace("```", "")
    )

    event_dict = json.loads(cleaned_response)

    event = CalendarEvent(**event_dict)

    if not event.title or event.title == "...":
        event.title = input("Enter title: ")

    if not event.date or event.date == "...":
        event.date = input("Enter date: ")

    if not event.time or event.time == "...":
        event.time = input("Enter time: ")

    if not event.participants:
        participants = input(
            "Enter participants (comma separated): "
        )

        event.participants = [
            p.strip()
            for p in participants.split(",")
        ]
    if not event.duration_minutes:
        duration = input(
            "Enter duration in minutes: "
        )

        event.duration_minutes = int(duration)

    tools["create"](event)

else:
    tools[request.action]()


    
