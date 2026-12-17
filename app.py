"""Streamlit chatbot. Run: make run"""

import streamlit as st

from creatorops.agent.graph import Copilot
from creatorops.auth import check_login, load_users

EXAMPLES = [
    "Can I rely only on Instagram's paid partnership tool to disclose a sponsorship?",
    "Under the TikTok branded content policy valid in December 2024, could creators promote alcohol?",
    "Is contract C003 exclusive, and what are its payment terms?",
    "Which creator had the highest engagement rate on Instagram Reels in July 2026?",
]


@st.cache_resource(show_spinner="Loading the assistant...")
def get_copilot() -> Copilot:
    return Copilot()


def login_page() -> None:
    if not load_users():
        st.info("No account yet. Create one in a terminal with `make user`, then reload this page.")
        return
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Log in"):
            if check_login(username, password):
                st.session_state.user = username.strip().lower()
                st.rerun()
            st.error("Wrong username or password.")


def show_source(source: dict) -> None:
    n, kind = source["n"], source["kind"]
    if kind == "document":
        st.markdown(f"**[{n}] {source['title']}**")
        details = [source["section"], source["platform"]]
        if source["snapshot_date"]:
            details.append(f"version {source['version']}, snapshot {source['snapshot_date']}")
        st.caption(" · ".join(d for d in details if d))
        st.text(source["text"])
        if source["source_url"]:
            st.link_button("Original page", source["source_url"])
    elif kind == "sql":
        st.markdown(f"**[{n}] SQL result**")
        st.code(source["query"], language="sql", wrap_lines=True)
        st.dataframe([dict(zip(source["columns"], row)) for row in source["rows"]])
    elif kind == "comparison":
        old, new = source["old_version"], source["new_version"]
        st.markdown(f"**[{n}] {source['title']}**: {old['snapshot_date']} → {new['snapshot_date']}")
        for change in source["changes"]:
            st.caption(f"{change['change']}: {change['section']}")
            text = change.get("diff") or [change.get("new_text") or change.get("old_text")]
            st.code("\n".join(text), language="diff", wrap_lines=True)
    elif kind == "compliance":
        st.markdown(f"**[{n}] Caption check: {source['verdict'].replace('_', ' ')}**")
        for problem in source["problems"]:
            st.markdown(f"- {problem['message']}")


def show_message(message: dict) -> None:
    with st.chat_message(message["role"]):
        st.markdown(message["content"].replace("$", "\\$"))  # "$" would start a LaTeX formula
        result = message.get("result")
        if not result:
            return
        if result["unverified"]:
            st.warning("This answer cites no source. Check it against the results below.")
        sources = result["sources"]
        if not result["unverified"]:
            sources = [s for s in sources if s["n"] in result["citations"]]
        if sources:
            with st.expander(f"Sources ({len(sources)})"):
                for source in sources:
                    show_source(source)


st.set_page_config(page_title="CreatorOps Copilot", page_icon="💬")
st.title("CreatorOps Copilot")
st.caption("Ask about platform rules, brand contracts and creator performance.")

if "user" not in st.session_state:
    login_page()
    st.stop()

with st.sidebar:
    st.write(f"Logged in as **{st.session_state.user}**")
    if st.button("Log out"):
        st.session_state.clear()
        st.rerun()

messages = st.session_state.setdefault("messages", [])
question = st.chat_input("Ask a question...")

if messages:
    if st.button("New chat"):
        messages.clear()
        st.rerun()
elif not question:
    for example in EXAMPLES:
        if st.button(example):
            question = example

for message in messages:
    show_message(message)

if question:
    history = []
    if messages:  # the last exchange, with the complete version of the question
        last = messages[-1]["result"]
        history = [last["question"], last["answer"]]
    messages.append({"role": "user", "content": question})
    show_message(messages[-1])
    try:
        with st.spinner("Searching the sources..."):
            result = get_copilot().ask(question, history)
    except Exception as error:
        messages.pop()
        st.error(f"The assistant failed ({error}). Is Ollama running?")
        st.stop()
    messages.append({"role": "assistant", "content": result["answer"], "result": result})
    st.rerun()
