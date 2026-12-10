
import json
from pathlib import Path

import streamlit as st
import pandas as pd
from search_adapter import (
    search_faculty,
    get_profile_count,
    SEARCH_MODEL
)
from evaluation import save_feedback, load_feedback


st.set_page_config(
    page_title="Illinois Connect",
    page_icon="🎓",
    layout="wide"
)


# -----------------------------
# Styling
# -----------------------------

st.markdown("""
<style>
    .block-container {
        max-width: 1100px;
        padding-top: 2.5rem;
        padding-bottom: 3rem;
    }

    .search-header {
        background: #EFF6FF;
        border: 1px solid #DBEAFE;
        border-radius: 12px;
        padding: 24px 28px;
        margin-bottom: 20px;
    }

    .search-header h2 {
        color: #1E293B;
        margin: 0 0 8px 0;
        padding: 0;
        font-size: 27px;
    }

    .search-header p {
        color: #64748B;
        margin: 0;
        font-size: 15px;
    }

    div[data-testid="stVerticalBlockBorderWrapper"] {
        border-color: #E2E8F0;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 24px;
    }

    .stTabs [data-baseweb="tab"] {
        font-size: 15px;
        padding: 10px 16px;
    }
</style>
""", unsafe_allow_html=True)


# -----------------------------
# Load data
# -----------------------------
@st.cache_data
def get_indexed_count():
    return get_profile_count()

@st.cache_data
def get_evaluation_queries():
    path = Path(__file__).parent / "evaluation_queries.json"

    if not path.exists():
        return []

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)

try:
    profile_count = get_indexed_count()
    backend_ready = True

except Exception:
    profile_count = None
    backend_ready = False
# -----------------------------
# Session state
# -----------------------------

defaults = {
    "query": "",
    "active_query": "",
    "results": [],
    "searched": False,
    "search_id": 0,
    "ratings": {},
    "feedback_saved": False,
    "search_error": "",
    "feedback_error": ""
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# -----------------------------
# Search
# -----------------------------

def run_search():
    query = st.session_state.query.strip()

    if not query:
        st.session_state.searched = False
        st.session_state.results = []
        st.session_state.ratings = {}
        return

    st.session_state.active_query = query
    st.session_state.search_id += 1
    st.session_state.searched = True
    st.session_state.ratings = {}
    st.session_state.feedback_saved = False
    st.session_state.search_error = ""
    st.session_state.feedback_error = ""

    try:
        st.session_state.results = search_faculty(
            query, top_k=10
        )

    except Exception as error:
        st.session_state.results = []
        st.session_state.search_error = str(error)


def suggested_search(topic):
    st.session_state.query = topic
    run_search()


# -----------------------------
# Faculty profile display
# -----------------------------

def display_section(title, values):
    if not values:
        return

    st.markdown(f"**{title}**")

    if isinstance(values, list):
        for value in values:
            st.write(f"• {value}")
    else:
        st.write(values)


def display_inline_section(title, values):
    if not values:
        return

    st.markdown(f"**{title}**")

    if isinstance(values, list):
        st.write(" · ".join(map(str, values)))
    else:
        st.write(values)


def update_rating(rank, widget_key):
    st.session_state.ratings[rank] = (
        st.session_state[widget_key]
    )


def display_profile(profile, rank):

    with st.container(border=True):

        left, right = st.columns([8, 1])

        with left:
            st.subheader(
                profile.get("name") or "Unknown name"
            )

        with right:
            st.caption(f"Rank #{rank}")

        if profile.get("position"):
            st.write(profile["position"])

        if profile.get("affiliation"):
            st.caption(profile["affiliation"])

        matched_fields = profile.get("matched_fields") or []
        matched_terms = profile.get("matched_terms") or []

        if matched_fields:
            st.caption(
                "Matched in: " + ", ".join(matched_fields)
            )

        if matched_terms:
            st.caption(
                "Matching terms: " + ", ".join(matched_terms)
            )

        interests = profile.get("research_interests")
        skills = profile.get("skills")

        display_inline_section(
            "Research interests", interests
        )

        display_inline_section("Skills", skills)

        if not interests and not skills:
            st.caption(
                "Research interests and skills are not "
                "available in this profile."
            )

        with st.expander("More information"):
            display_section(
            "Research details", profile.get("research")
            )

            display_section(
                "Recent courses taught", profile.get("courses")
            )
            display_section(
                "Education", profile.get("education")
            )

            display_section(
                "Experience", profile.get("experience")
            )

            display_section(
                "Projects", profile.get("projects")
            )

            display_section(
                "Publications", profile.get("publications")
            )

            display_section(
                "Contact", profile.get("contact")
            )

            display_section(
                "Other links", profile.get("social_links")
            )

        url = profile.get("source_url") or ""

        if url.startswith(("https://", "http://")):
            st.link_button("View faculty website", url)

        st.divider()

        widget_key = (
            f"rating_{st.session_state.search_id}_{rank}"
        )

        labels = {
            0: "Not relevant",
            1: "Somewhat relevant",
            2: "Very relevant"
        }

        if widget_key not in st.session_state:
            st.session_state[widget_key] = (
                st.session_state.ratings.get(rank)
            )

        st.segmented_control(
            "How relevant is this result?",
            options=[0, 1, 2],
            format_func=lambda value: labels[value],
            key=widget_key,
            on_change=update_rating,
            args=(rank, widget_key),
            disabled=st.session_state.feedback_saved
        )


# -----------------------------
# Feedback
# -----------------------------

def submit_feedback():
    results = st.session_state.results

    ratings = [
        st.session_state.ratings.get(rank)
        for rank in range(1, len(results) + 1)
    ]

    if not results or any(r is None for r in ratings):
        return

    try:
        save_feedback(
            st.session_state.active_query,
            results,
            ratings,
            search_model=SEARCH_MODEL
        )

        st.session_state.feedback_saved = True
        st.session_state.feedback_error = ""

    except Exception as error:
        st.session_state.feedback_error = str(error)


# -----------------------------
# Header and navigation
# -----------------------------

header_left, header_right = st.columns([4, 1])

with header_left:
    st.title("Illinois Connect")
    st.caption("University of Illinois Urbana-Champaign")

with header_right:
    st.metric(
        "Indexed faculty profiles",
        profile_count if backend_ready else "Unavailable"
    )

if not backend_ready:
    st.caption(
        "Retrieval backend is not initialized."
    )
search_tab, evaluation_tab, about_tab = st.tabs([
    "Search",
    "Evaluation",
    "About"
])


# -----------------------------
# Search tab
# -----------------------------

with search_tab:

    st.markdown("""
    <div class="search-header">
        <h2>Find faculty at Illinois</h2>
        <p>
            Search by name, research interest,
            or area of expertise.
        </p>
    </div>
    """, unsafe_allow_html=True)

    with st.form("search_form", border=False):

        search_col, button_col = st.columns([5, 1])

        with search_col:
            st.text_input(
                "Search faculty",
                placeholder="e.g. Computer vision and robotics",
                key="query",
                label_visibility="collapsed"
            )

        with button_col:
            st.form_submit_button(
                "Search",
                type="primary",
                width="stretch",
                on_click=run_search,
                disabled=not backend_ready
            )

    st.caption("Popular research areas")

    topics = [
        "Machine Learning",
        "Cybersecurity",
        "Robotics",
        "Data Science"
    ]

    columns = st.columns(len(topics))

    for column, topic in zip(columns, topics):
        with column:
            st.button(
                topic,
                width="stretch",
                on_click=suggested_search,
                args=(topic,),
                disabled=not backend_ready
            )

    st.divider()

    if not st.session_state.searched:

        st.subheader("Explore the faculty directory")

        st.write(
            "Find faculty members whose research matches "
            "your interests. Browse their academic background, "
            "research topics, publications, and contact information."
        )

        st.caption(
            "Try a research area such as distributed systems "
            "or search for a specific professor by name."
        )

    else:

        results = st.session_state.results
        query = st.session_state.active_query

        st.subheader(f'Results for "{query}"')

        if st.session_state.search_error:
            st.error(
                "Unable to complete the search: "
                + st.session_state.search_error
            )

        elif not results:
            st.info(
                "No matching faculty found. "
                "Try another name or a broader research topic."
            )

        else:

            st.caption(f"{len(results)} results found")

            with st.expander("How to rate search results"):
                st.write(
                    "Rate each profile based on how well it "
                    "matches what you were looking for."
                )

                st.markdown("""
                - **Not relevant:** No meaningful connection
                  to your search.
                - **Somewhat relevant:** Related expertise,
                  but not a direct match.
                - **Very relevant:** Strong connection to
                  your search topic.
                """)

                st.caption(
                    "Your ratings help us measure search "
                    "quality. They do not change the current "
                    "ranking."
                )

            for rank, profile in enumerate(results, start=1):
                display_profile(profile, rank)

            completed = sum(
                st.session_state.ratings.get(rank) is not None
                for rank in range(1, len(results) + 1)
            )

            st.progress(completed / len(results))

            st.caption(
                f"{completed} of {len(results)} results rated"
            )

            if st.session_state.feedback_error:
                st.error(st.session_state.feedback_error)

            if st.session_state.feedback_saved:
                st.success(
                    "Feedback saved. Visit the Evaluation "
                    "tab to view your search metrics."
                )

            else:
                st.button(
                    "Save search feedback",
                    type="primary",
                    on_click=submit_feedback,
                    disabled=completed != len(results)
                )


# -----------------------------
# Evaluation tab
# -----------------------------

with evaluation_tab:

    st.header("Search evaluation")

    st.write(
        "Measure how accurately the search engine "
        "finds and ranks relevant faculty profiles."
    )

    st.caption(f"Current search model: {SEARCH_MODEL}")

    st.write(
        "The search engine uses fielded BM25 to rank "
        "faculty profiles. Longer queries can also use "
        "Ollama query expansion and reciprocal rank fusion."
    )

    st.caption(
        "Short queries or queries without available Ollama "
        "expansion use fielded BM25."
    )

    st.caption(
        "Interactive nDCG uses the retrieved profiles as "
        "its relevance judgment set. It does not account "
        "for relevant profiles that were never retrieved."
    )

    try:
        feedback = [
            entry for entry in load_feedback()
            if entry.get("search_model") == SEARCH_MODEL
        ]

    except Exception as error:
        feedback = []
        st.error(f"Unable to load feedback: {error}")

    if not feedback:

        st.info(
            "No feedback has been submitted for this search "
            "model yet. Search for a topic, rate the returned "
            "profiles, and save your feedback."
        )

    else:

        df = pd.DataFrame(feedback)

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Evaluated searches",
            len(df)
        )

        col2.metric(
            "Mean Precision@10",
            f"{df['precision_at_10'].mean():.3f}"
        )

        col3.metric(
            "Mean nDCG@10",
            f"{df['ndcg_at_10'].mean():.3f}"
        )

        st.divider()

        st.subheader("Performance by query")

        summary = df.groupby("query", as_index=False)[[
            "precision_at_10",
            "ndcg_at_10"
        ]].mean()

        st.bar_chart(
            summary,
            x="query",
            y=["precision_at_10", "ndcg_at_10"],
            color=["#2563EB", "#93C5FD"]
        )

        st.subheader("Feedback history")

        history = df[[
            "query",
            "precision_at_10",
            "ndcg_at_10",
            "timestamp"
        ]].copy()

        history.columns = [
            "Search query",
            "Precision@10",
            "nDCG@10",
            "Submitted at"
        ]

        st.dataframe(
            history,
            hide_index=True,
            use_container_width=True
        )

        st.download_button(
            "Download evaluation summary",
            data=history.to_csv(index=False),
            file_name="evaluation_results.csv",
            mime="text/csv"
        )

        # Export individual faculty judgments as well.
        detailed_rows = []

        for entry in feedback:
            for result in entry["results"]:
                detailed_rows.append({
                    "evaluation_id": entry.get("evaluation_id"),
                    "query": entry["query"],
                    "search_model": entry["search_model"],
                    "timestamp": entry["timestamp"],
                    **result
                })

        detailed_df = pd.DataFrame(detailed_rows)

        st.download_button(
            "Download individual relevance ratings",
            data=detailed_df.to_csv(index=False),
            file_name="relevance_ratings.csv",
            mime="text/csv"
        )

        with st.expander("View individual relevance ratings"):

            for entry in reversed(feedback):

                st.markdown(f"**{entry['query']}**")
                st.caption(entry["timestamp"])

                result_df = pd.DataFrame(entry["results"])

                st.dataframe(
                    result_df,
                    hide_index=True,
                    use_container_width=True
                )

    st.divider()

    st.subheader("Standard evaluation queries")

    st.write(
        "These queries provide a consistent starting point "
        "for testing different retrieval approaches."
    )

    evaluation_queries = get_evaluation_queries()

    if evaluation_queries:

        evaluated_queries = {
            entry["query"].strip().lower()
            for entry in feedback
        }

        completed_queries = sum(
            query.lower() in evaluated_queries
            for query in evaluation_queries
        )

        st.progress(
            completed_queries / len(evaluation_queries)
        )

        st.caption(
            f"{completed_queries} of "
            f"{len(evaluation_queries)} queries evaluated"
        )

        query_rows = []

        for query in evaluation_queries:
            evaluated = query.lower() in evaluated_queries

            query_rows.append({
                "Query": query,
                "Status": (
                    "Evaluated" if evaluated else "Pending"
                )
            })

        st.dataframe(
            pd.DataFrame(query_rows),
            hide_index=True,
            use_container_width=True
        )

    with st.expander("Understanding the evaluation metrics"):

        st.markdown("""
        **Precision@10**

        The number of relevant profiles among the first
        ten results divided by ten.

        Both somewhat relevant and very relevant profiles
        count as relevant. If fewer than ten results are
        returned, the remaining positions contribute zero.

        **nDCG@10**

        Normalized Discounted Cumulative Gain measures
        how well the search results are ordered.

        Highly relevant results contribute more than
        somewhat relevant results. Results near the top
        receive greater weight.

        Both metrics range from 0 to 1, with higher
        values indicating better retrieval performance.

        The interactive dashboard compares the returned
        ranking with an ideal ordering of those same
        judged profiles.
        """)


# -----------------------------
# About tab
# -----------------------------

with about_tab:

    st.header("About Illinois Connect")

    st.write(
        "Illinois Connect is a faculty search application "
        "developed for CS 410 Text Information Systems "
        "at the University of Illinois."
    )

    st.write(
        "The project helps students discover researchers "
        "and potential mentors based on shared academic "
        "and professional interests."
    )

    st.subheader("How it works")

    st.markdown("""
    1. Faculty information is collected from publicly
    available university webpages and stored in Supabase.
    2. Faculty profiles are cleaned and organized into
    searchable documents.
    3. Pyserini indexes the documents using Lucene.
    4. Fielded BM25 ranks profiles, giving additional
    weight to research information.
    5. Longer queries can use Ollama query expansion
    and reciprocal rank fusion.
    6. Users provide relevance feedback to evaluate
    retrieval performance.
    """)

    st.subheader("Project team")

    st.markdown("""
    - **Anshi Mathur:** Data collection and processing
    - **Rakshita Kunde:** Information retrieval and ranking
    - **Stephanie Tian:** User interface and evaluation
    """)

    st.subheader("Data limitations")

    st.write(
        "Faculty information is automatically extracted "
        "from public webpages and may be incomplete or "
        "outdated. Refer to the original faculty websites "
        "for official information."
    )

    st.write(
        "The application searches faculty profiles rather "
        "than course descriptions or course schedules."
    )
