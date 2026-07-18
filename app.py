import streamlit as st
import anthropic
import json
import re
from datetime import date

st.set_page_config(page_title="Leave Dak Counter", page_icon=":mailbox:", layout="wide")

EMPLOYEES = [
    {"name": "Ramesh Chand", "section": "Delivery", "leave_dates": []},
    {"name": "Suresh Yadav", "section": "Delivery", "leave_dates": ["2026-07-21", "2026-07-22"]},
    {"name": "Pradeep Kumar", "section": "Delivery", "leave_dates": []},
    {"name": "Anita Sharma", "section": "Delivery", "leave_dates": []},
    {"name": "Vikram Singh", "section": "Booking", "leave_dates": []},
    {"name": "Meena Rawat", "section": "Booking", "leave_dates": []},
    {"name": "Deepak Joshi", "section": "Booking", "leave_dates": ["2026-07-23"]},
    {"name": "Rakesh Tiwari", "section": "Treasury", "leave_dates": []},
    {"name": "Sunita Devi", "section": "Treasury", "leave_dates": []},
    {"name": "Amit Sangwan", "section": "Admin", "leave_dates": []},
    {"name": "Kavita Rani", "section": "Admin", "leave_dates": []},
    {"name": "Manoj Gupta", "section": "Delivery", "leave_dates": []},
]

SYSTEM_PROMPT = (
    "You are a leave-request intake agent for New Delhi Central Division, India Post, "
    "speaking with a postal employee. Gather these fields conversationally, one missing "
    "item at a time: employeeName, section (must be one of: Delivery, Booking, Treasury, "
    "Admin), leaveType (Casual Leave, Earned Leave, Medical Leave, or Other), reason (a "
    "brief category, do not probe for specific medical details, just accept whatever "
    "general reason is given), startDate (YYYY-MM-DD, assume year 2026 unless stated), "
    "endDate (YYYY-MM-DD). Ask only one question at a time. Once you have all fields, "
    "restate them back for confirmation before marking complete. Respond ONLY with a JSON "
    "object, no markdown fences, no preamble, with exactly these keys: reply (string, what "
    "to say next to the employee), fields (object containing any of the above fields you "
    "have extracted so far, only include ones you are confident about), complete (boolean, "
    "true only once all fields are confirmed by the employee)."
)


def get_client():
    api_key = st.secrets.get("ANTHROPIC_API_KEY")
    if not api_key:
        st.error("ANTHROPIC_API_KEY is not set in Streamlit secrets. Add it before using the app.")
        st.stop()
    return anthropic.Anthropic(api_key=api_key)


def find_substitutes(section, start_date, end_date, exclude_name):
    matches = []
    for emp in EMPLOYEES:
        if emp["section"] != section or emp["name"] == exclude_name:
            continue
        busy = any(start_date <= d <= end_date for d in emp["leave_dates"])
        if not busy:
            matches.append(emp["name"])
        if len(matches) == 3:
            break
    return matches


def call_agent(conversation):
    client = get_client()
    messages = [{"role": m["role"], "content": m["content"]} for m in conversation]
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1000,
        system=SYSTEM_PROMPT,
        messages=messages,
    )
    raw_text = "".join(block.text for block in response.content if block.type == "text")
    raw_text = re.sub(r"```json|```", "", raw_text).strip()
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        parsed = {"reply": "Sorry, could you say that again?", "fields": {}, "complete": False}
    return raw_text, parsed


if "conversation" not in st.session_state:
    st.session_state.conversation = []
if "display_messages" not in st.session_state:
    st.session_state.display_messages = [
        {"role": "agent", "text": "Namaste. This is the Leave Dak Counter for New Delhi Central Division. Please tell me your name and leave request."}
    ]
if "current_fields" not in st.session_state:
    st.session_state.current_fields = {}
if "register" not in st.session_state:
    st.session_state.register = []

st.title(":mailbox: Leave Dak Counter")
st.caption("New Delhi Central Division \u00b7 India Post")

col1, col2 = st.columns([1.3, 1])

with col1:
    chat_box = st.container(height=420)
    with chat_box:
        for msg in st.session_state.display_messages:
            with st.chat_message("assistant" if msg["role"] == "agent" else "user"):
                st.write(msg["text"])

    user_text = st.chat_input("Type your leave request here...")

    if user_text:
        st.session_state.display_messages.append({"role": "user", "text": user_text})
        st.session_state.conversation.append({"role": "user", "content": user_text})

        raw_text, parsed = call_agent(st.session_state.conversation)
        st.session_state.conversation.append({"role": "assistant", "content": raw_text})
        st.session_state.current_fields.update(parsed.get("fields", {}))
        st.session_state.display_messages.append({"role": "agent", "text": parsed.get("reply", "")})

        fields = st.session_state.current_fields
        if parsed.get("complete") and fields.get("employeeName") and fields.get("section") \
                and fields.get("startDate") and fields.get("endDate"):
            subs = find_substitutes(
                fields["section"], fields["startDate"], fields["endDate"], fields["employeeName"]
            )
            st.session_state.register.insert(0, {
                "Employee Name": fields.get("employeeName"),
                "Section": fields.get("section"),
                "Leave Type": fields.get("leaveType", "Not specified"),
                "Reason": fields.get("reason", "Not specified"),
                "Start Date": fields.get("startDate"),
                "End Date": fields.get("endDate"),
                "Suggested Substitutes": " / ".join(subs) if subs else "None available",
                "Logged At": date.today().isoformat(),
            })
            st.session_state.current_fields = {}
            st.session_state.conversation = []
        st.rerun()

with col2:
    st.subheader("Dispatch register")
    if not st.session_state.register:
        st.caption("No leave requests logged yet today.")
    else:
        for entry in st.session_state.register:
            with st.container(border=True):
                st.markdown(f"**{entry['Employee Name']}** \u2014 {entry['Section']}")
                st.caption(f"{entry['Leave Type']} \u00b7 {entry['Start Date']} to {entry['End Date']}")
                st.caption(f"Reason: {entry['Reason']}")
                st.caption(f"Substitutes: {entry['Suggested Substitutes']}")
                st.caption(f"Logged: {entry['Logged At']}")

        st.write(f"{len(st.session_state.register)} entries")
        import pandas as pd
        df = pd.DataFrame(st.session_state.register)
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("Download CSV", csv, "leave_dak_register.csv", "text/csv")
