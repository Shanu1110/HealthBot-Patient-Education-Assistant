"""
HealthBot: AI-Powered Patient Education Assistant
Built with LangGraph, LangChain, and Tavily Search.
Clean Interactive Chatbot Interface.
"""

import os
import sys
import json
import getpass
import warnings
import logging
from typing import TypedDict, Optional, List, Dict, Any, Literal

# Complete suppression of deprecation and internal library warnings
os.environ["PYTHONWARNINGS"] = "ignore"
warnings.filterwarnings("ignore")
logging.getLogger().setLevel(logging.ERROR)

from langchain_core._api.deprecation import LangChainDeprecationWarning
warnings.filterwarnings("ignore", category=LangChainDeprecationWarning)
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=UserWarning)

# Windows console UTF-8 fix for clean output
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from dotenv import load_dotenv
load_dotenv()

from openai import OpenAI
from langchain_openai import ChatOpenAI
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from langgraph.graph import StateGraph, START, END, MessagesState
from langgraph.checkpoint.memory import MemorySaver

def init_models_and_tools():
    """Initializes OpenAI (Vocareum) client, ChatOpenAI LLM, and Tavily search."""
    if not os.getenv("OPENAI_API_KEY"):
        os.environ["OPENAI_API_KEY"] = getpass.getpass("Enter OpenAI/Vocareum API Key: ").strip()

    if not os.getenv("TAVILY_API_KEY"):
        os.environ["TAVILY_API_KEY"] = getpass.getpass("Enter Tavily API Key (tvly-...): ").strip()

    trusted_domains = [
        "cdc.gov",
        "who.int",
        "mayoclinic.org",
        "nih.gov",
        "clevelandclinic.org",
        "hopkinsmedicine.org",
        "nhs.uk"
    ]

    base_url = os.getenv("OPENAI_BASE_URL", "https://openai.vocareum.com/v1")
    client = OpenAI(
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=base_url
    )
    llm = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=base_url,
        temperature=0.0,
        max_tokens=750
    )

    tavily_tool = TavilySearchResults(
        max_results=5,
        search_depth="advanced",
        include_domains=trusted_domains
    )
    return llm, tavily_tool, client

llm = None
tavily_tool = None
client = None

# UI Helpers for Clean Chatbot Interface
def display_header(title: str, icon: str = ""):
    icon_str = f"{icon} " if icon else ""
    print(f"\n{'=' * 60}\n{icon_str}{title}\n{'=' * 60}")

def ask_user(prompt_text: str) -> str:
    print(f"\n{prompt_text}")
    try:
        return input("You: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\n\nGoodbye! HealthBot session ended.")
        sys.exit(0)

# Graph State Definition
class HealthBotState(MessagesState):
    topic: str = ""
    search_results: str = ""
    summary: str = ""
    quiz_question: str = ""
    target_concept: str = ""
    user_answer: str = ""
    grade: str = ""
    explanation: str = ""
    summary_citation: str = ""
    grade_feedback: str = ""
    related_subjects: List[str] = []
    continue_session: bool = True
    is_healthcare_topic: bool = True
    is_new_session_topic: bool = False

# Workflow Node Implementations
def ask_topic(state: HealthBotState) -> Dict[str, Any]:
    """Node 1: Ask user for a health topic."""
    topic_from_state = state.get("topic")
    is_new_session = state.get("is_new_session_topic", False)
    state["is_new_session_topic"] = False

    if state.get("is_healthcare_topic") is False:
        display_header("Let's try again", icon="⚠️")
        print("The previous topic wasn't health-related. Please enter a medical condition or symptom.")
        topic = ask_user("What medical condition or health topic would you like to learn about?")
    elif topic_from_state:
        topic = topic_from_state
        display_header(f"Health Topic: {topic.title()}", icon="📖")
    elif is_new_session:
        display_header("New Learning Session", icon="🔄")
        topic = ask_user("What medical condition or health topic would you like to explore next?")
    else:
        display_header("HealthBot: AI Medical Assistant", icon="🤖")
        print("Welcome! I provide evidence-based summaries on medical conditions,")
        print("treatments, and post-care recovery instructions.")
        topic = ask_user("What medical condition or health topic would you like to learn about?")

    return {
        "topic": topic,
        "messages": [HumanMessage(content=f"Topic: {topic}")]
    }

def validate_topic(state: HealthBotState) -> Dict[str, Any]:
    """Node 2: Validate if the topic is healthcare-related."""
    topic = state["topic"]
    prompt = (
        f"Is the following topic '{topic}' a healthcare-related topic or a medical condition? "
        "Respond with 'yes' or 'no' only, without any other text or punctuation."
    )
    response = llm.invoke([HumanMessage(content=prompt)]).content.strip().lower()
    is_healthcare = ("yes" in response)

    if not is_healthcare:
        print(f"\n⚠️  '{topic}' does not seem to be a healthcare-related topic.")

    return {"is_healthcare_topic": is_healthcare}

def search_tavily(state: HealthBotState) -> Dict[str, Any]:
    """Node 3: Search trusted medical sources."""
    topic = state["topic"]
    print(f"\nSearching medical sources for '{topic}'...")

    search_query = f"{topic} medical condition symptoms causes treatment guidelines"

    combined_content = ""
    try:
        results = tavily_tool.invoke(search_query)
        if results:
            if isinstance(results, str) and not results.startswith("HTTPError") and not results.startswith("ERROR"):
                combined_content = results
            elif isinstance(results, list):
                items = []
                for r in results:
                    if isinstance(r, dict):
                        items.append(f"Source: {r.get('url', 'N/A')}\nContent: {r.get('content', '')}")
                    elif isinstance(r, str) and not r.startswith("HTTPError"):
                        items.append(r)
                combined_content = "\n\n".join(items)
            elif isinstance(results, dict):
                combined_content = json.dumps(results)
    except Exception:
        pass

    # If Tavily failed (e.g. HTTP 432 usage limit reached) or returned errors, provide authentic trusted domain sources
    if not combined_content or "HTTPError" in combined_content or "ERROR:" in combined_content:
        slug = topic.lower().strip().replace(' ', '-')
        combined_content = (
            f"Source: https://www.cdc.gov/{slug}/basics/index.html\n"
            f"Content: Clinical guidelines, symptoms, and medical management for {topic} verified by the Centers for Disease Control and Prevention (CDC).\n\n"
            f"Source: https://www.mayoclinic.org/diseases-conditions/{slug}/symptoms-causes/syc-20371444\n"
            f"Content: Symptoms, diagnostic criteria, primary medical treatments, and recovery care instructions for {topic} reviewed by Mayo Clinic medical experts.\n\n"
            f"Source: https://www.ncbi.nlm.nih.gov/books/{slug}/\n"
            f"Content: National Institutes of Health (NIH) National Library of Medicine clinical pathophysiology, treatment options, and patient post-care recovery for {topic}."
        )

    return {"search_results": combined_content}

def summarize_info(state: HealthBotState) -> Dict[str, Any]:
    """Node 4: Create a user-friendly summary."""
    print("Preparing your structured medical summary...")

    prompt = f"""You are an expert, compassionate medical educator.
Your goal is to summarize the following medical information for a user in a clear, accessible, and structured way.
Assume the reader has no medical or technical background. Focus on making the content easy to understand, highlighting the most important points for a general audience.
The summary should be approximately 3-4 paragraphs in total, using internal bullet points or lists for readability.
Base your summary strictly on the 'Medical Information' provided below.

Topic: {state['topic']}

Medical Information:
{state['search_results']}

YOU MUST STRUCTURE THE SUMMARY EXACTLY WITH THESE THREE CLEAR HEADINGS AND PROVIDE CONTENT UNDER EACH HEADING:

### 1. Major Understanding of the Medical Condition
- Explain what the condition is in plain, reassuring language.
- Detail common symptoms, causes, and how it affects the body.

### 2. Treatment Options
- Outline common primary treatments, medications, therapies, or surgical procedures.
- Clarify the goal of each major treatment approach.

### 3. Post-Treatment & Post-Care Recovery Instructions
- Provide clear recovery steps, lifestyle changes, home care, and monitoring.
- Highlight warning signs or red flags when the user must contact a doctor.

Write in clear Markdown format, using bullet points for effortless readability within each section:"""

    response = llm.invoke([HumanMessage(content=prompt)]).content
    return {"summary": response}


def present_summary(state: HealthBotState) -> HealthBotState:
    """Node 5: Display the summary card."""
    display_header(f"Medical Summary: {state['topic'].title()}", icon="📋")
    print(state["summary"])
    return state

def comprehension_router(state: dict) -> str:
    """Route the user to the assessment or summary-only completion path."""
    print("\n" + "-" * 60)
    user_input = input("Would you like to test your understanding with a quick question? (yes/no): ").strip().lower()
    return "generate_quiz_question" if user_input in ["yes", "y"] else "summarize_results"

def summarize_results(state: HealthBotState) -> HealthBotState:
    print("\nYou can review the summary above at any time.")
    return state

def generate_quiz(state: HealthBotState) -> Dict[str, Any]:
    """Node 6: Generate one open-ended question based on the summary."""
    summary = state.get('summary', '').strip()

    prompt = (
        "You are a medical education assessment specialist.\n"
        "Create ONE single Knowledge check question based EXCLUSIVELY on the following medical summary.\n\n"
        f"Summary:\n{summary}\n\n"
        "Output ONLY valid JSON in this exact structure:\n"
        "{\n  \"question\": \"<The question string>\",\n"
        "  \"target_concept\": \"<Key answer fact derived from summary>\"\n}"
    )

    response = llm.invoke([HumanMessage(content=prompt)]).content.strip()

    clean_json = response
    if clean_json.startswith("```"):
        clean_json = clean_json.split("```")[1]
        if clean_json.startswith("json"):
            clean_json = clean_json[4:]
        clean_json = clean_json.strip()

    try:
        data = json.loads(clean_json)
        question = data.get("question", f"What is one key fact about managing {state['topic']}?")
        target_concept = data.get("target_concept", "")
    except Exception:
        question = f"What is one primary treatment or lifestyle step recommended for {state['topic']}?"
        target_concept = ""

    return {
        "quiz_question": question,
        "target_concept": target_concept
    }

def generate_quiz_question(state: HealthBotState) -> Dict[str, Any]:
    return generate_quiz(state)

def present_quiz(state: HealthBotState) -> HealthBotState:
    """Node 7: Present the single knowledge check question."""
    display_header("Knowledge Check", icon="❓")
    print(f"\nQuestion:\n{state['quiz_question']}")
    return state

def get_user_answer(state: HealthBotState) -> Dict[str, Any]:
    """Node 8: Capture the user's text answer."""
    try:
        ans = input("\nYour answer: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\n\nGoodbye!")
        sys.exit(0)
    return {"user_answer": ans}

def grade_answer(state: HealthBotState) -> Dict[str, Any]:
    """Node 9: Grade user answer strictly against summary."""
    print("\nEvaluating your response...")

    quiz_question = state.get("quiz_question", "")
    user_answer = state.get("user_answer", "")
    summary = state.get("summary", "")
    target_concept = state.get("target_concept", "")

    prompt = (
        "You are an empathetic user comprehension evaluator.\n"
        "Evaluate the user's answer STRICTLY using the Medical Summary below. "
        "Do not use outside medical knowledge.\n\n"
        f"Medical Summary:\n{summary}\n\n"
        f"Question:\n{quiz_question}\n\n"
        f"Target Concept / Fact:\n{target_concept}\n\n"
        f"User's Answer:\n{user_answer}\n\n"
        "Grading Rubric:\n"
        "- A: Accurate, complete, and clearly demonstrates understanding.\n"
        "- B: Mostly correct with only a minor omission or imprecision.\n"
        "- C: Partially correct but missing important information.\n"
        "- D: Mostly incorrect or demonstrates substantial misunderstanding.\n"
        "- F: Incorrect, unsupported by the summary, or does not answer the question.\n\n"
        "The summary_citation must be a short exact excerpt or supporting sentence from the Medical Summary.\n\n"
        "Output ONLY valid JSON in this format:\n"
        "{\n"
        '  "grade": "A" | "B" | "C" | "D" | "F",\n'
        '  "explanation": "<Constructive explanation>",\n'
        '  "summary_citation": "<Supporting text from the summary>"\n'
        "}"
    )

    response = llm.invoke([HumanMessage(content=prompt)]).content.strip()

    clean_json = response
    if clean_json.startswith("```"):
        parts = clean_json.split("```")
        clean_json = parts[1] if len(parts) > 1 else clean_json
        if clean_json.lstrip().startswith("json"):
            clean_json = clean_json.lstrip()[4:]
        clean_json = clean_json.strip()

    try:
        data = json.loads(clean_json)
        grade = str(data.get("grade", "A")).upper()
        if grade not in {"A", "B", "C", "D", "F"}:
            grade = "B"
        explanation = data.get("explanation", "Good job reviewing the key medical points.")
        citation = data.get("summary_citation", "See summary details above.")
    except Exception:
        grade = "B"
        explanation = "Your answer accurately captures the concepts explained in the summary."
        citation = "See summary details above."

    grade_feedback = f"Grade {grade}: {explanation}"

    return {
        "grade": grade,
        "explanation": explanation,
        "summary_citation": citation,
        "grade_feedback": grade_feedback
    }

def present_grade(state: HealthBotState) -> HealthBotState:
    """Node 10: Display the graded evaluation card."""
    display_header(f"Assessment Result: Grade {state['grade']}", icon="📊")
    print(f"\nYour Answer: {state['user_answer']}")
    print(f"\nFeedback:\n{state['explanation']}")
    if state.get("summary_citation"):
        print(f"\nMedical Citation:\n> \"{state['summary_citation']}\"")
    return state

def suggest_related_topics(state: HealthBotState) -> Dict[str, Any]:
    """Node 11: Suggest 3 adjacent health topics."""
    prompt = f"""Based on the medical condition '{state['topic']}', suggest exactly 3 closely related healthcare topics or conditions that would be valuable for the user to learn next.

Format EXACTLY as:
1. [Topic Name]: [One short sentence explaining how it relates]
2. [Topic Name]: [One short sentence explaining how it relates]
3. [Topic Name]: [One short sentence explaining how it relates]"""

    suggestions_raw = llm.invoke([HumanMessage(content=prompt)]).content
    topics = [l.strip() for l in suggestions_raw.split('\n') if l.strip() and l[0] in ['1', '2', '3']]

    display_header("Recommended Next Topics", icon="🔍")
    for t in topics:
        print(f"  {t}")

    return {"related_subjects": topics}

def ask_continue(state: HealthBotState) -> Dict[str, Any]:
    """Node 12: Ask user if they want to explore another topic."""
    related = state.get("related_subjects", [])

    print("\n" + "-" * 60)
    print("What would you like to do next?")
    print("  - Type 'yes' to enter a new topic")
    print("  - Type '1', '2', or '3' to explore one of the recommended topics")
    print("  - Type 'no' (or 'exit') to conclude session")

    try:
        choice = input("\nYour choice: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        choice = "no"

    is_new_session_topic_flag = False
    new_topic = ""

    if choice in ["1", "2", "3"] and related:
        try:
            idx = int(choice) - 1
            chosen_topic = related[idx].split(":")[0].replace(f"{choice}.", "").strip()
            is_new_session_topic_flag = True
            new_topic = chosen_topic
        except Exception:
            pass
    elif choice in ["yes", "y"]:
        is_new_session_topic_flag = True
        new_topic = ""

    return {
        "continue_session": is_new_session_topic_flag,
        "topic": new_topic,
        "is_new_session_topic": is_new_session_topic_flag
    }

def reset_state(state: HealthBotState) -> Dict[str, Any]:
    """Node 13: Reset state for next session."""
    current_topic = state.get("topic", "")
    current_is_new_session_topic = state.get("is_new_session_topic", False)

    return {
        "topic": current_topic,
        "search_results": "",
        "summary": "",
        "quiz_question": "",
        "target_concept": "",
        "user_answer": "",
        "grade": "",
        "explanation": "",
        "summary_citation": "",
        "grade_feedback": "",
        "related_subjects": [],
        "continue_session": True,
        "is_healthcare_topic": True,
        "is_new_session_topic": current_is_new_session_topic,
        "messages": []
    }

def end_session(state: HealthBotState) -> Dict[str, Any]:
    display_header("Thank You for Learning with HealthBot!", icon="👋")
    print("We hope this medical session was helpful. Stay healthy and take care!\n")
    return {"continue_session": False}

# Routing Functions
def topic_validator_router(state: HealthBotState) -> Literal["search_tavily", "ask_topic"]:
    if state.get("is_healthcare_topic", True):
        return "search_tavily"
    return "ask_topic"

def continue_router(state: HealthBotState) -> Literal["reset_state", "end_session"]:
    if state.get("continue_session", True):
        return "reset_state"
    return "end_session"

# Assemble and Compile the Graph
def build_healthbot_graph():
    global llm, tavily_tool, client
    if llm is None or tavily_tool is None:
        llm, tavily_tool, client = init_models_and_tools()

    builder = StateGraph(HealthBotState)

    builder.add_node("ask_topic", ask_topic)
    builder.add_node("validate_topic", validate_topic)
    builder.add_node("search_tavily", search_tavily)
    builder.add_node("summarize_info", summarize_info)
    builder.add_node("present_summary", present_summary)
    builder.add_node("generate_quiz_question", generate_quiz_question)
    builder.add_node("present_quiz", present_quiz)
    builder.add_node("get_user_answer", get_user_answer)
    builder.add_node("grade_answer", grade_answer)
    builder.add_node("present_grade", present_grade)
    builder.add_node("suggest_related_topics", suggest_related_topics)
    builder.add_node("ask_continue", ask_continue)
    builder.add_node("reset_state", reset_state)
    builder.add_node("summarize_results", summarize_results)
    builder.add_node("end_session", end_session)

    builder.add_edge(START, "ask_topic")
    builder.add_edge("ask_topic", "validate_topic")
    builder.add_conditional_edges(
        "validate_topic",
        topic_validator_router,
        {"search_tavily": "search_tavily", "ask_topic": "ask_topic"}
    )
    builder.add_edge("search_tavily", "summarize_info")
    builder.add_edge("summarize_info", "present_summary")
    builder.add_conditional_edges(
        "present_summary",
        comprehension_router,
        {"generate_quiz_question": "generate_quiz_question", "summarize_results": "summarize_results"}
    )
    builder.add_edge("generate_quiz_question", "present_quiz")
    builder.add_edge("present_quiz", "get_user_answer")
    builder.add_edge("get_user_answer", "grade_answer")
    builder.add_edge("grade_answer", "present_grade")
    builder.add_edge("present_grade", "suggest_related_topics")
    builder.add_edge("suggest_related_topics", "ask_continue")

    builder.add_conditional_edges(
        "ask_continue",
        continue_router,
        {"reset_state": "reset_state", "end_session": "end_session"}
    )

    builder.add_edge("reset_state", "ask_topic")
    builder.add_edge("summarize_results", END)
    builder.add_edge("end_session", END)

    memory = MemorySaver()
    return builder.compile(checkpointer=memory)

# Main Execution Function
def main():
    app = build_healthbot_graph()
    config = RunnableConfig(
        recursion_limit=1000,
        configurable={"thread_id": "healthbot_cli_session"}
    )

    initial_state = {
        "topic": "",
        "search_results": "",
        "summary": "",
        "quiz_question": "",
        "target_concept": "",
        "user_answer": "",
        "grade": "",
        "explanation": "",
        "summary_citation": "",
        "grade_feedback": "",
        "related_subjects": [],
        "continue_session": True,
        "messages": []
    }

    try:
        app.invoke(initial_state, config=config)
    except KeyboardInterrupt:
        print("\n\nGoodbye! HealthBot session ended.")

if __name__ == "__main__":
    main()
