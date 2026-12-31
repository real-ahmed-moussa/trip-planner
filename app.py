"""
app.py
─────────────────────────────────────────────────────────────────
Gradio UI for the AI Travel Planner.

Layout:
  ┌──────────────┬─────────────────────────────────────┐
  │   INPUTS     │   AGENT STATUS LOG (task callbacks) │
  ├──────────────┴─────────────────────────────────────┤
  │  TABS: Budget Chart | Itinerary Accordion | PDF    │
  └────────────────────────────────────────────────────┘

The crew runs in a background thread so the Gradio event loop stays
responsive. A queue bridges the thread and the streaming generator.
─────────────────────────────────────────────────────────────────
"""

import os
import queue
import threading
import tempfile
from dotenv import load_dotenv

import gradio as gr
import matplotlib
matplotlib.use("Agg")      # non-interactive backend — required for threading
import matplotlib.pyplot as plt

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer,
    Table, TableStyle, HRFlowable,
)

from crew import build_crew

load_dotenv(override=True)


# ── Budget Chart ───────────────────────────────────────────────────────────────

def generate_budget_chart(breakdown: dict) -> plt.Figure:
    """Horizontal bar chart from {category: usd_amount} dict."""
    categories = list(breakdown.keys())
    values     = [float(v) for v in breakdown.values()]
    total      = sum(values)

    PALETTE = ["#534AB7", "#0F6E56", "#E85D24", "#BA7517", "#3B8BD4", "#993556"]

    fig, ax = plt.subplots(figsize=(8, 3.8))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    bars = ax.barh(categories, values,
                   color=PALETTE[:len(categories)],
                   edgecolor="none", height=0.55)

    for bar, val in zip(bars, values):
        ax.text(bar.get_width() + total * 0.012,
                bar.get_y() + bar.get_height() / 2,
                f"${val:,.0f}",
                va="center", ha="left", fontsize=10, color="#333")

    ax.set_xlabel("USD", fontsize=10)
    ax.set_title(f"Budget Allocation  ·  Total: ${total:,.0f} USD",
                 fontsize=12, pad=10, color="#222")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(left=False)
    ax.set_xlim(0, max(values) * 1.22)
    ax.invert_yaxis()
    fig.tight_layout()
    return fig


# ── Itinerary HTML Accordion ───────────────────────────────────────────────────

def build_itinerary_html(itinerary_data) -> str:
    """
    Converts an ItineraryOutput pydantic model into a styled HTML accordion.
    Falls back to a <pre> block if structured data is unavailable.
    """
    if itinerary_data is None:
        return "<p style='color:gray'>No itinerary generated yet.</p>"

    if hasattr(itinerary_data, "model_dump"):
        data = itinerary_data.model_dump()
    elif isinstance(itinerary_data, dict):
        data = itinerary_data
    else:
        return f"<pre style='white-space:pre-wrap;font-size:14px'>{itinerary_data}</pre>"

    days  = data.get("days", [])
    tips  = data.get("tips", [])
    total = data.get("total_cost_usd", 0)
    dest  = data.get("destination", "")

    DAY_COLORS = ["#534AB7", "#0F6E56", "#E85D24", "#BA7517", "#3B8BD4", "#993556"]

    html = (
        f"<h3 style='margin:0 0 14px;font-size:17px'>"
        f"{dest} &nbsp;·&nbsp; {len(days)}-day itinerary "
        f"&nbsp;·&nbsp; Est. ${total:,.0f} USD</h3>"
    )

    for day in days:
        num   = day.get("day_number", "?")
        title = day.get("title", "")
        cost  = day.get("estimated_cost_usd", 0)
        color = DAY_COLORS[(int(num) - 1) % len(DAY_COLORS)]

        html += f"""
<details style='margin-bottom:8px;border:1px solid #ddd;border-radius:8px;overflow:hidden'>
  <summary style='padding:11px 16px;background:{color}18;cursor:pointer;
                  font-weight:500;font-size:15px;list-style:none;
                  display:flex;justify-content:space-between;align-items:center'>
    <span>Day {num} &mdash; {title}</span>
    <span style='font-size:12px;color:#666;font-weight:400'>~${cost:,.0f}</span>
  </summary>
  <div style='padding:14px 16px;font-size:14px;line-height:1.75'>
    <p><strong>Morning</strong><br>{day.get("morning","")}</p>
    <p><strong>Afternoon</strong><br>{day.get("afternoon","")}</p>
    <p><strong>Evening</strong><br>{day.get("evening","")}</p>
    <p style='margin-top:10px;padding:8px 12px;background:#f6f6f6;
              border-radius:6px;font-size:13px'>
      <strong>Stay:</strong> {day.get("accommodation","")}
    </p>
  </div>
</details>"""

    if tips:
        html += "<h4 style='margin:18px 0 8px'>Practical Tips</h4><ul style='font-size:14px;line-height:1.8'>"
        for tip in tips:
            html += f"<li>{tip}</li>"
        html += "</ul>"

    return html


# ── PDF Generation ─────────────────────────────────────────────────────────────

def generate_pdf(inputs: dict, itinerary_data, budget_data, raw_result: str) -> str:
    """
    Builds a formatted PDF and returns the temp file path.
    Falls back to raw text if pydantic parsing failed upstream.
    """
    dest = inputs.get("destination", "trip").replace(" ", "_")
    tmp  = tempfile.NamedTemporaryFile(
        suffix=".pdf", delete=False, prefix=f"travel_plan_{dest}_"
    )

    doc    = SimpleDocTemplate(tmp.name, pagesize=A4,
                                leftMargin=2*cm, rightMargin=2*cm,
                                topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle("TitleS", parent=styles["Heading1"],
        fontSize=22, textColor=colors.HexColor("#534AB7"), spaceAfter=4)
    h2_style = ParagraphStyle("H2S", parent=styles["Heading2"],
        fontSize=14, textColor=colors.HexColor("#0F6E56"), spaceBefore=14, spaceAfter=6)
    h3_style = ParagraphStyle("H3S", parent=styles["Heading3"],
        fontSize=12, textColor=colors.HexColor("#E85D24"), spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("BodyS", parent=styles["BodyText"], fontSize=11, leading=17)

    content = []

    # Title block
    content.append(Paragraph(f"Travel Plan: {inputs.get('destination', '')}", title_style))
    content.append(Paragraph(
        f"{inputs.get('num_travelers')} traveler(s)  |  "
        f"{inputs.get('num_days')} days  |  "
        f"Budget: ${float(inputs.get('budget', 0)):,.0f} USD  |  "
        f"Style: {inputs.get('travel_style', '')}",
        styles["Normal"]))
    content.append(Spacer(1, 0.3*cm))
    content.append(HRFlowable(width="100%", color=colors.HexColor("#534AB7"), thickness=1.5))
    content.append(Spacer(1, 0.3*cm))

    # Budget table
    content.append(Paragraph("Budget Breakdown", h2_style))
    if budget_data and hasattr(budget_data, "model_dump"):
        bd = budget_data.model_dump()
        rows = [
            ["Category",        "USD"],
            ["Flights",         f"${bd.get('flights_usd', 0):,.0f}"],
            ["Accommodation",   f"${bd.get('accommodation_usd', 0):,.0f}"],
            ["Food & Dining",   f"${bd.get('food_usd', 0):,.0f}"],
            ["Activities",      f"${bd.get('activities_usd', 0):,.0f}"],
            ["Local Transport", f"${bd.get('local_transport_usd', 0):,.0f}"],
            ["Miscellaneous",   f"${bd.get('misc_usd', 0):,.0f}"],
            ["TOTAL",           f"${bd.get('total_usd', inputs.get('budget', 0)):,.0f}"],
        ]
        t = Table(rows, colWidths=[10*cm, 4*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0),  (-1,  0), colors.HexColor("#534AB7")),
            ("TEXTCOLOR",     (0, 0),  (-1,  0), colors.white),
            ("FONTNAME",      (0, 0),  (-1,  0), "Helvetica-Bold"),
            ("ROWBACKGROUNDS",(0, 1),  (-1, -2), [colors.white, colors.HexColor("#F4F4F8")]),
            ("BACKGROUND",    (0, -1), (-1, -1), colors.HexColor("#E8E6F8")),
            ("FONTNAME",      (0, -1), (-1, -1), "Helvetica-Bold"),
            ("GRID",          (0, 0),  (-1, -1), 0.4, colors.HexColor("#CCCCDD")),
            ("ROWHEIGHT",     (0, 0),  (-1, -1), 20),
            ("LEFTPADDING",   (0, 0),  (-1, -1), 8),
        ]))
        content.append(t)
        if bd.get("notes"):
            content.append(Spacer(1, 0.2*cm))
            content.append(Paragraph(f"Note: {bd['notes']}", styles["Italic"]))
    else:
        content.append(Paragraph("Budget data unavailable.", body))

    content.append(Spacer(1, 0.4*cm))

    # Itinerary
    content.append(Paragraph("Day-by-Day Itinerary", h2_style))
    if itinerary_data and hasattr(itinerary_data, "model_dump"):
        itin = itinerary_data.model_dump()
        for day in itin.get("days", []):
            content.append(Paragraph(f"Day {day['day_number']} — {day['title']}", h3_style))
            content.append(Paragraph(f"<b>Morning:</b> {day['morning']}", body))
            content.append(Paragraph(f"<b>Afternoon:</b> {day['afternoon']}", body))
            content.append(Paragraph(f"<b>Evening:</b> {day['evening']}", body))
            content.append(Paragraph(f"<b>Stay:</b> {day['accommodation']}", body))
            content.append(Paragraph(
                f"<i>Estimated daily cost: ${day['estimated_cost_usd']:,.0f} USD</i>",
                styles["Italic"]))
        tips = itin.get("tips", [])
        if tips:
            content.append(Paragraph("Practical Tips", h2_style))
            for tip in tips:
                content.append(Paragraph(f"• {tip}", body))
    else:
        content.append(Paragraph(raw_result.replace("\n", "<br/>"), body))

    doc.build(content)
    return tmp.name


# ── Main Planner Handler ───────────────────────────────────────────────────────

TASK_NAMES = [
    "Budget Analysis",
    "Destination Research",
    "Transport Search",
    "Accommodation Search",
    "Local Experiences",
    "Itinerary Build",
]

def run_planner(origin, destination, budget, travelers, days, style, dietary, special):
    """
    Generator that:
      1. Runs the crew in a background thread (keeps Gradio responsive)
      2. Yields incremental status messages via a queue + task_callback
      3. On completion, yields the chart figure, itinerary HTML, and PDF path
    """
    if not destination.strip():
        yield "Please enter a destination.", None, "", None
        return

    inputs = {
        "origin":              origin.strip() or "an unspecified city",
        "destination":         destination.strip(),
        "budget":              float(budget),
        "num_travelers":       int(travelers),
        "num_days":            int(days),
        "travel_style":        style,
        "dietary_preferences": dietary.strip() or "none",
        "special_requests":    special.strip() or "none",
    }

    # Ensure memory directory exists before the crew tries to write to it
    os.makedirs("./memory", exist_ok=True)

    log_queue    = queue.Queue()
    result_store = {}
    task_counter = [0]

    def on_task_done(task_output):
        name    = TASK_NAMES[task_counter[0]] if task_counter[0] < len(TASK_NAMES) else "Task"
        snippet = str(task_output.raw)[:180].replace("\n", " ")
        log_queue.put(f"[{name}]  {snippet}...\n\n")
        task_counter[0] += 1

    def crew_thread():
        try:
            c      = build_crew(task_callback=on_task_done)
            result = c.kickoff(inputs=inputs)
            result_store["result"] = result
        except Exception as exc:
            result_store["error"] = str(exc)
        finally:
            log_queue.put(None)   # sentinel — signals the generator to stop

    threading.Thread(target=crew_thread, daemon=True).start()

    log = f"Planning your {int(days)}-day trip to {destination}...\n\n"
    yield log, None, "<p style='color:gray'>Agents are working...</p>", None

    while True:
        try:
            msg = log_queue.get(timeout=360)   # 6-minute hard timeout per task
        except queue.Empty:
            log += "\nTimed out waiting for an agent response.\n"
            break
        if msg is None:
            break
        log += msg
        yield log, None, "<p style='color:gray'>Agents still working...</p>", None

    if "error" in result_store:
        yield f"{log}\nError: {result_store['error']}", None, "", None
        return

    result = result_store["result"]
    log   += "\nAll agents done. Building outputs...\n"
    yield log, None, "<p>Rendering...</p>", None

    # Extract structured pydantic outputs from completed tasks
    task_outputs = getattr(result, "tasks_output", [])

    budget_pydantic    = None
    itinerary_pydantic = None

    try:
        budget_pydantic = task_outputs[0].pydantic
    except (IndexError, AttributeError):
        pass

    try:
        itinerary_pydantic = task_outputs[5].pydantic
    except (IndexError, AttributeError):
        pass

    # Budget chart
    if budget_pydantic:
        bd = budget_pydantic.model_dump()
        chart_data = {
            "Flights":         bd.get("flights_usd", 0),
            "Accommodation":   bd.get("accommodation_usd", 0),
            "Food & Dining":   bd.get("food_usd", 0),
            "Activities":      bd.get("activities_usd", 0),
            "Local Transport": bd.get("local_transport_usd", 0),
            "Miscellaneous":   bd.get("misc_usd", 0),
        }
    else:
        # Fallback to default allocation percentages
        b = float(budget)
        chart_data = {
            "Flights":         round(b * 0.30, 2),
            "Accommodation":   round(b * 0.28, 2),
            "Food & Dining":   round(b * 0.18, 2),
            "Activities":      round(b * 0.12, 2),
            "Local Transport": round(b * 0.07, 2),
            "Miscellaneous":   round(b * 0.05, 2),
        }

    chart     = generate_budget_chart(chart_data)
    itin_html = build_itinerary_html(itinerary_pydantic or str(result.raw))
    pdf_path  = generate_pdf(inputs, itinerary_pydantic, budget_pydantic, str(result.raw))

    log += "Done!\n"
    yield log, chart, itin_html, pdf_path


# ── Gradio UI ──────────────────────────────────────────────────────────────────

TRAVEL_STYLES = [
    "Budget backpacker",
    "Mid-range explorer",
    "Luxury traveller",
    "Family-friendly",
    "Adventure seeker",
    "Cultural immersion",
    "Slow travel / remote work",
]

with gr.Blocks(title="AI Travel Planner", theme=gr.themes.Soft()) as demo:

    gr.Markdown(
        "# AI Travel Planner\n"
        "A CrewAI multi-agent system, hierarchical delegation, "
        "and short + long-term memory."
    )

    with gr.Row():
        with gr.Column(scale=1, min_width=320):
            gr.Markdown("### Trip Details")
            origin = gr.Textbox(label="Flying From",
                                placeholder="e.g. Toronto, Canada")
            destination = gr.Textbox(label="Destination",
                                     placeholder="e.g. Kyoto, Japan")
            with gr.Row():
                budget    = gr.Number(label="Total Budget (USD)",
                                      value=3000, minimum=100, precision=0)
                travelers = gr.Slider(label="Travelers",
                                      minimum=1, maximum=10, value=2, step=1)
            with gr.Row():
                days  = gr.Slider(label="Trip Length (days)",
                                  minimum=1, maximum=30, value=7, step=1)
                style = gr.Dropdown(label="Travel Style",
                                    choices=TRAVEL_STYLES,
                                    value="Mid-range explorer")
            dietary = gr.Textbox(label="Dietary Preferences",
                                 placeholder="e.g. vegetarian, no shellfish")
            special = gr.Textbox(label="Special Requests",
                                 placeholder="e.g. avoid long hikes, kid-friendly")
            run_btn = gr.Button("Plan my trip", variant="primary", size="lg")

        with gr.Column(scale=1, min_width=320):
            gr.Markdown("### Agent Activity")
            status_log = gr.Textbox(
                label="",
                lines=16,
                max_lines=24,
                placeholder="Agent task completions will stream here...",
                interactive=False,
            )

    gr.Markdown("---")
    with gr.Tabs():
        with gr.Tab("Budget Breakdown"):
            budget_chart = gr.Plot(label="")

        with gr.Tab("Day-by-Day Itinerary"):
            itinerary_html = gr.HTML(
                value="<p style='color:gray;padding:12px'>Results will appear here.</p>"
            )

        with gr.Tab("Download PDF"):
            pdf_output = gr.File(label="Travel Plan PDF", file_types=[".pdf"])
            gr.Markdown(
                "Your complete personalised travel plan as a formatted PDF.\n\n"
                "*Generated fresh on each run and stored in a temp directory.*"
            )

    run_btn.click(
        fn=run_planner,
        inputs=[origin, destination, budget, travelers, days, style, dietary, special],
        outputs=[status_log, budget_chart, itinerary_html, pdf_output],
    )


if __name__ == "__main__":
    demo.launch(share=False)
