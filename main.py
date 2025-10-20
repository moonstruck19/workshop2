import openai
import streamlit as st
from datetime import datetime
import os
from dotenv import load_dotenv
import traceback
import json
from onboarding_data import onboarding_steps, hr_contacts

load_dotenv()
# ---- API Client ----
client = openai.OpenAI(
    base_url=os.getenv("OPENAI_BASE_URL"),
    api_key= os.getenv("OPENAI_API_KEY")
)

# ---- Logging ----
def log_error(e):
    with open("error.log", "a", encoding="utf-8") as f:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        f.write(f"[{timestamp}] ERROR: {str(e)}\n")
        f.write(traceback.format_exc() + "\n\n")

# ---- Helper Functions ----
def get_onboarding_step(step_name, is_vi):
    for step in onboarding_steps:
        if step_name.lower() in step["title_en"].lower() or step_name.lower() in step["title_vi"].lower():
            return step["guide_vi"] if is_vi else step["guide_en"]
    return "Không tìm thấy bước này." if is_vi else "Sorry, I couldn’t find that step."

def contact_hr(department, is_vi):
    info = hr_contacts.get(department, hr_contacts["general"])
    return info["vi"] if is_vi else info["en"]

# ---- Core AI Logic ----
def onboarding_assistant(messages, is_vi):
    try:
        functions = [
            {
                "name": "get_onboarding_step",
                "description": "Get onboarding step instructions",
                "parameters": {
                    "type": "object",
                    "properties": {"step_name": {"type": "string"}},
                    "required": ["step_name"]
                }
            },
            {
                "name": "contact_hr",
                "description": "Get HR or IT contact info",
                "parameters": {
                    "type": "object",
                    "properties": {"department": {"type": "string"}},
                    "required": ["department"]
                }
            }
        ]

        completion = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            functions=functions,
            function_call="auto",
        )

        response = completion.choices[0].message

        # ---- Handle function call ----
        if getattr(response, "function_call", None):
            func_name = response.function_call.name
            func_args = json.loads(response.function_call.arguments)

            if func_name == "get_onboarding_step":
                result = get_onboarding_step(func_args["step_name"], is_vi)
            elif func_name == "contact_hr":
                result = contact_hr(func_args["department"], is_vi)
            else:
                result = "❓ Unknown function."

            return result

        # ---- Otherwise, normal chat ----
        return response.content or (
            "Xin lỗi, tôi chưa hiểu câu hỏi." if is_vi else "Sorry, I didn’t understand that."
        )

    except openai.AuthenticationError:
        st.error("🚫 Authentication failed — please check your API key.")
        return None
    except openai.RateLimitError:
        st.error("⚠️ Rate limit reached — please wait a few seconds.")
        return None
    except openai.APIConnectionError:
        st.error("🌐 Connection issue — please check your internet.")
        return None
    except Exception as e:
        st.error(f"❌ Unexpected error: {str(e)}")
        log_error(e)
        return None


# ---- Streamlit Chat UI ----
st.set_page_config(page_title="💼 Employee Onboarding Assistant", page_icon="🤖", layout="centered")
st.title("💼 Onboarding Assistant")
st.caption("A bilingual HR chatbot to guide you through onboarding — Trợ lý nhân sự song ngữ hỗ trợ bạn làm quen công việc!")

# ---- Sidebar ----
with st.sidebar:
    st.header("🌐 Language / Ngôn ngữ")
    lang = st.radio("Choose your language:", ["English", "Tiếng Việt"])
    is_vi = (lang == "Tiếng Việt")

    st.markdown("---")
    st.info("💡 Ask about company onboarding, HR, or IT setup.")

# ---- Session State for Chat ----
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": "You are a friendly HR assistant helping new employees with onboarding and HR queries."},
    ]

# Display previous messages
for msg in st.session_state.messages[1:]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ---- Chat Input ----
if user_input := st.chat_input("💬 Ask about onboarding, HR, or IT..."):
    # Add user message
    st.session_state.messages.append({"role": "user", "content": user_input})

    # Display user message
    with st.chat_message("user"):
        st.markdown(user_input)

    # Get AI response
    with st.chat_message("assistant"):
        with st.spinner("🤔 Thinking..."):
            reply = onboarding_assistant(st.session_state.messages, is_vi)
            if reply:
                st.markdown(reply)
            else:
                reply = "⚠️ No response. Please try again later."
                st.warning(reply)

    # Add assistant reply
    st.session_state.messages.append({"role": "assistant", "content": reply})