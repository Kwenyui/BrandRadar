import streamlit as st
import pandas as pd
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv
from wordcloud import WordCloud
import matplotlib.pyplot as plt

from config import MONITOR_INTERVAL_HOURS
from utils.db import init_db, save_posts, save_summary, get_recent_posts, get_recent_summaries
from utils.helpers import make_pdf_brief

from services.youtube_service import fetch_youtube_posts
from services.linkedin_service import fetch_linkedin_posts_public
from services.instagram_service import fetch_instagram_posts_public
from services.tiktok_service import fetch_tiktok_posts_public
from services.ai_service import summarize_posts_to_trends, generate_text

load_dotenv()
st.set_page_config(page_title="BrandRadar — Influencer Trend Tracker", layout="wide")
st.title("BrandRadar — Influencer Trend Tracker 🚀")

def render_post_preview(post):
    """
    Renders a post as a visual preview card with thumbnail, title, summary, handle/platform, and link.
    Works dynamically for YouTube, LinkedIn, Instagram, and TikTok.
    """
    platform = post.get("platform", "Unknown")
    handle = post.get("handle", "Unknown")
    title = post.get("title") or post.get("content", "")[:50]  # fallback to snippet
    summary = post.get("summary") or post.get("content", "")[:100]
    url = post.get("url") or "#"

    # Determine thumbnail dynamically
    if platform == "YouTube":
        video_id = post.get("video_id") or post.get("id")
        thumbnail = f"https://img.youtube.com/vi/{video_id}/maxresdefault.jpg" if video_id else "https://via.placeholder.com/320x180.png?text=No+Image"
    elif platform == "LinkedIn":
        thumbnail = post.get("logo_url") or post.get("image_url") or "https://via.placeholder.com/320x180.png?text=No+Image"
    elif platform in ["Instagram", "TikTok"]:
        thumbnail = post.get("image_url") or post.get("thumbnail_url") or "https://via.placeholder.com/320x180.png?text=No+Image"
    else:
        thumbnail = "https://via.placeholder.com/320x180.png?text=No+Image"

    # Display post visually
    st.image(thumbnail, use_container_width=True)
    st.subheader(f"{handle} — {platform}")
    st.write(f"**{title}**")
    st.caption(summary)
    st.markdown(f"[View on {platform}]({url})")
    st.divider()

conn = init_db()
if "scheduler_started" not in st.session_state:
    st.session_state.scheduler_started = False
if "monitoring" not in st.session_state:
    st.session_state.monitoring = False
if "chat" not in st.session_state:
    st.session_state.chat = []

# Sidebar controls
st.sidebar.header("Monitor Settings")
platform = st.sidebar.selectbox("Platform", ["YouTube", "LinkedIn", "Instagram", "Tiltok"])
handles_input = st.sidebar.text_area(
    "Handles / IDs (comma-separated):")
interval_hours = st.sidebar.number_input("Interval (hours)", 1, 168, MONITOR_INTERVAL_HOURS)

colA, colB, colC = st.sidebar.columns(3)
with colA:
    fetch_now = st.button("Fetch Now")
with colB:
    start_monitor = st.button("Start")
with colC:
    stop_monitor = st.button("Stop")

def _fetch_for_handles(handles, platform_name):
    results = {}
    for h in handles:
        try:
            if platform_name == "YouTube":
                posts = fetch_youtube_posts(h, max_results=5)  # accepts ID, @handle, or channel URL
            elif platform_name == "LinkedIn":
                posts = fetch_linkedin_posts_public(h, max_count=5, within_hours=48)
            elif platform_name == "Instagram":
                posts = fetch_instagram_posts_public(h, max_count=5, within_hours=48)
            else:  # TikTok
                posts = fetch_tiktok_posts_public(h, max_count=5, within_hours=48)

            save_posts(conn, h, platform_name, posts)

            text_block = "\n\n".join(p.get("content", "") for p in posts) or "No content."
             # Summarize + Sentiment
            summary = summarize_posts_to_trends(text_block)
            sentiment = "neutral"
            if "good" in text_block.lower() or "success" in text_block.lower():
                sentiment = "positive"
            elif "bad" in text_block.lower() or "fail" in text_block.lower():
                sentiment = "negative"

            # Extract hashtags/keywords
            words = [w.strip("#,. ").lower() for w in text_block.split() if len(w) > 4]
            hashtags = [w for w in words if w.startswith("#")]
            top_keywords = sorted(set(words))[:10]

            save_summary(conn, h, platform_name, summary, top_keywords, sentiment)
            results[h] = {"summary": summary, "sentiment": sentiment, "hashtags": hashtags}
        except Exception as e:
            results[h] = {"summary": f"Error: {e}", "sentiment": "error", "hashtags": []}
    return results

# Background scheduler
scheduler = None
def start_scheduler(handles, platform_name, hours):
    global scheduler
    if scheduler:
        return
    scheduler = BackgroundScheduler()
    scheduler.add_job(_fetch_for_handles, "interval", hours=hours, args=[handles, platform_name])
    scheduler.start()

def stop_scheduler():
    global scheduler
    if scheduler:
        scheduler.shutdown(wait=False)
        scheduler = None

# Actions
handles_list = [h.strip() for h in handles_input.split(",") if h.strip()]
if fetch_now:
    if not handles_list and platform != "LinkedIn":
        st.warning("Add at least one handle/channel ID.")
    else:
        with st.spinner("Fetching and summarizing…"):
            results = _fetch_for_handles(handles_list or ["ORG"], platform)
        st.success("Done.")
        for k, v in results.items():
            st.subheader(k)
            st.write(v)

        pdf_path = make_pdf_brief("48-hour Trend Brief", results, path="trend_brief.pdf")
        with open(pdf_path, "rb") as f:
            st.download_button("Download Trend Brief (PDF)", f, file_name="trend_brief.pdf")

if start_monitor:
    if not handles_list and platform != "LinkedIn":
        st.warning("Add handles before starting monitor.")
    else:
        start_scheduler(handles_list or ["ORG"], platform, interval_hours)
        st.session_state.monitoring = True
        st.session_state.scheduler_started = True
        st.success(f"Monitoring started (every {interval_hours}h).")

if stop_monitor:
    stop_scheduler()
    st.session_state.monitoring = False
    st.session_state.scheduler_started = False
    st.info("Monitoring stopped.")

# Dashboard
st.header("📊 Dashboard")
col1, col2 = st.columns(2)

with col1:
    st.subheader("Recent Posts — Visual Previews")
    posts_df = get_recent_posts(conn, limit=50)

    if not posts_df.empty:
        num_cols = 3  # 3-column grid for compactness
        cols = st.columns(num_cols)

        for i, (_, post) in enumerate(posts_df.iterrows()):
            with cols[i % num_cols]:
                platform = post["platform"]
                handle = post["handle"]
                title = post.get("title") or post.get("content", "")[:40]  # shorter title
                summary = post.get("summary") or post.get("content", "")[:60]  # shorter summary
                url = post.get("url") or "#"

                # Smaller thumbnail
                if platform == "YouTube":
                    video_id = post.get("video_id") or post.get("id")
                    thumbnail = f"https://img.youtube.com/vi/{video_id}/mqdefault.jpg" if video_id else "https://via.placeholder.com/160x90.png?text=No+Image"
                elif platform == "LinkedIn":
                    thumbnail = post.get("logo_url") or post.get("image_url") or "https://via.placeholder.com/160x90.png?text=No+Image"
                elif platform in ["Instagram", "TikTok"]:
                    thumbnail = post.get("image_url") or post.get("thumbnail_url") or "https://via.placeholder.com/160x90.png?text=No+Image"
                else:
                    thumbnail = "https://via.placeholder.com/160x90.png?text=No+Image"

                st.image(thumbnail, use_column_width=True)
                st.markdown(f"**{handle} — {platform}**")
                st.write(f"{title}")
                st.caption(summary)
                st.markdown(f"[View]({url})")
                st.divider()
    else:
        st.info("No posts available yet.")

with col2:
    st.subheader("Recent Summaries")
    sums_df = get_recent_summaries(conn, limit=200)
    st.dataframe(sums_df[["handle","platform","summary","top_keywords","sentiment","created_at"]])

# ---------- Compact Dashboard Layout ---------- #
if not sums_df.empty:
    col1, col2 = st.columns(2)

    # ---------- Sentiment Pie Chart (Left) ---------- #
    with col1:
        st.subheader("😀 Sentiment Distribution")
        sentiment_counts = sums_df["sentiment"].value_counts()
        fig, ax = plt.subplots(figsize=(4, 4))
        ax.pie(
            sentiment_counts,
            labels=sentiment_counts.index,
            autopct="%1.1f%%",
            startangle=90,
            wedgeprops={"edgecolor": "w", "linewidth": 1}
        )
        ax.axis("equal")
        st.pyplot(fig)

    # ---------- Hashtag Word Cloud (Right) ---------- #
    with col2:
        st.subheader("🔥 Trending Hashtags")
        all_tags = []
        for _, r in sums_df.iterrows():
            if r["top_keywords"]:
                all_tags.extend(r["top_keywords"].split(","))
        if all_tags:
            wc = WordCloud(
                width=400,
                height=200,
                background_color="white",
                colormap="viridis",
                prefer_horizontal=1.0,
                max_words=50
            ).generate(" ".join(all_tags))
            fig, ax = plt.subplots(figsize=(6, 3))
            ax.imshow(wc, interpolation="bilinear")
            ax.axis("off")
            plt.tight_layout()
            st.pyplot(fig)

    # ---------- Engagement Leaderboard (Full width below) ---------- #
    st.subheader("🏆 Top Active Handles (last 48h)")
    leaderboard = sums_df["handle"].value_counts().reset_index()
    leaderboard.columns = ["Handle", "Posts Count"]
    st.table(leaderboard.head(5))

# ---------- AI Brand Coach Panel ---------- #
st.subheader("🧠 AI Brand Coach Advice")
with st.expander("View Strategic Recommendations"):
    context_df = get_recent_summaries(conn, limit=50)
    context = "\n\n".join([f"{r['handle']} ({r['platform']}): {r['summary']}" for _, r in context_df.iterrows()])

    with st.spinner("BrandRadar is analyzing trends…"):
        from services.ai_service import generate_text
        try:
            advice = generate_text(
                f"Here are competitor summaries:\n{context}\n\n"
                "Give 3 strategic recommendations for a brand team to act on these trends."
            )
        except Exception as e:
            advice = f"[AI error] Could not generate strategic recommendations: {e}"

    st.markdown(f"**Recommendations:**\n{advice}")

# Live chat
st.header("💬 Live Chat with BrandRadar")
for m in st.session_state.chat:
    who = "You" if m["role"] == "user" else "BrandRadar"
    st.markdown(f"**{who}:** {m['content']}")

user_q = st.text_input("Ask about your tracked influencers (e.g., 'What is trending on Channel X?')")

if st.button("Send"):
    if user_q.strip():
        # Append user message first
        st.session_state.chat.append({"role": "user", "content": user_q})

        # Show spinner while AI generates
        with st.spinner("BrandRadar is thinking…"):
            context_df = get_recent_summaries(conn, limit=50)
            context = "\n\n".join([f"{r['handle']} ({r['platform']}): {r['summary']}" for _, r in context_df.iterrows()])
            from services.ai_service import generate_text
            try:
                answer = generate_text(f"Context:\n{context}\n\nUser question:\n{user_q}\n\nAnswer clearly and briefly.")
            except Exception as e:
                answer = f"[AI error] Could not generate response: {e}"

        # Append AI answer
        st.session_state.chat.append({"role": "assistant", "content": answer})
        
        # Force rerun to display the new messages
        st.rerun()


# ================== 🎮 Fun Zone - AI Trivia ==================
st.header("🎮 Fun Zone — Play with AI")
colA, colB = st.columns([3,2])  # separate question & leaderboard

with colA:
    if "question" not in st.session_state:
        st.session_state.question = None
        st.session_state.answer = None

    username = st.text_input("Enter your name for leaderboard:", key="trivia_user")

    if st.button("Get Trivia Question"):
        from services.ai_service import generate_text
        qna = generate_text(
            "Generate a fun trivia question with 4 multiple-choice answers (A, B, C, D) about branding, influencers, or marketing. "
            "Also tell me the correct answer letter. Format: 'Q: ... Options: A)... B)... C)... D)... Correct: X'"
        )
        try:
            question, correct = qna.split("Correct:")
            st.session_state.question = question.strip()
            st.session_state.answer = correct.strip()
        except:
            st.session_state.question = qna
            st.session_state.answer = None

    if st.session_state.question:
        st.write(st.session_state.question)
        user_ans = st.text_input("Your Answer (A/B/C/D)", key="trivia_ans").upper()
        if user_ans and st.button("Submit Answer"):
            if user_ans == st.session_state.answer:
                st.success("✅ Correct!")
                st.session_state.score = st.session_state.get("score",0) + 1
            else:
                st.error(f"❌ Wrong! Correct answer: {st.session_state.answer}")
            st.info(f"Your Score: {st.session_state.score}")

            if username:
                from utils.db import save_score
                save_score(conn, username, st.session_state.score)

with colB:
    st.subheader("🏆 Leaderboard")
    from utils.db import get_leaderboard
    lb = get_leaderboard(conn, limit=5)  # smaller table
    st.dataframe(lb, height=200)  # compact height
