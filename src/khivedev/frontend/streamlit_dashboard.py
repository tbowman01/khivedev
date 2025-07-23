#!/usr/bin/env python3
# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
KhiveDev Streamlit Dashboard

Real-time dashboard for observing Claude Code hooks and recursive agent activity.
Shows live events, agent status, and system metrics using Streamlit.
"""

import json
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Page config
st.set_page_config(
    page_title="KhiveDev Dashboard",
    page_icon="🍀",
    layout="wide",
    initial_sidebar_state="expanded",
)


class KhiveDevStreamlitDashboard:
    """Streamlit dashboard for KhiveDev system."""

    def __init__(self):
        self.hook_log_path = Path("/tmp/khivedev_hook_events.log")
        self.events_cache = []
        self.last_load_time = 0
        self.cache_duration = 2  # seconds

    def load_events(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """Load hook events from log file with caching."""
        current_time = time.time()

        # Use cached data if recent and not forcing refresh
        if (
            not force_refresh
            and self.events_cache
            and current_time - self.last_load_time < self.cache_duration
        ):
            return self.events_cache

        events = []
        if self.hook_log_path.exists():
            try:
                with open(self.hook_log_path, "r") as f:
                    for line in f:
                        if line.strip():
                            try:
                                event = json.loads(line.strip())
                                # Parse timestamp
                                event["datetime"] = pd.to_datetime(event["timestamp"])
                                events.append(event)
                            except json.JSONDecodeError:
                                continue
            except Exception as e:
                st.error(f"Error loading events: {e}")

        self.events_cache = events
        self.last_load_time = current_time
        return events

    def get_metrics(self, events: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate system metrics from events."""
        if not events:
            return {
                "total_events": 0,
                "recent_events": 0,
                "hook_types": {},
                "active_agents": 0,
                "sessions": {},
                "recent_activity": [],
            }

        now = datetime.now()
        last_hour = now - timedelta(hours=1)
        last_5min = now - timedelta(minutes=5)

        # Convert timestamps for filtering
        recent_events = []
        very_recent_events = []
        hook_types = Counter()
        sessions = Counter()

        for event in events:
            event_time = event["datetime"]
            hook_types[event["event_type"]] += 1

            # Count sessions
            session_id = event.get("session_id")
            if session_id:
                sessions[session_id] += 1

            if event_time >= last_hour:
                recent_events.append(event)

            if event_time >= last_5min:
                very_recent_events.append(event)

        # Count agent spawns vs completions for active agents estimate
        agent_spawns = sum(1 for e in events if e["event_type"] == "pre_agent_spawn")
        agent_completions = sum(
            1 for e in events if e["event_type"] == "post_agent_spawn"
        )
        estimated_active_agents = max(0, agent_spawns - agent_completions)
        display_events = [] if events is None else (events[-100:] if len(events) > 100 else events)


        return {
            "total_events": len(events),
            "recent_events_1h": len(recent_events),
            "recent_events_5m": len(very_recent_events),
            "hook_types": dict(hook_types),
            "estimated_active_agents": estimated_active_agents,
            "sessions": dict(sessions),
            "unique_sessions": len(sessions),
            "latest_events": display_events,
        }

    def render_header(self):
        """Render dashboard header."""
        st.title("🍀 KhiveDev Real-time Dashboard")
        st.markdown("**Observing Claude Code hooks and recursive agent activity**")
        st.markdown("---")

        col1, col2, col3, col4 = st.columns([2, 1, 1, 1])

        with col1:
            if st.button("🔄 Refresh Data", type="primary"):
                st.rerun()

        with col2:
            auto_refresh = st.checkbox("Auto-refresh", value=True)

        with col3:
            refresh_rate = st.selectbox("Rate (s)", [1, 2, 5, 10], index=2)

        with col4:
            if st.button("🧹 Clear Cache"):
                self.events_cache = []
                st.rerun()

        return auto_refresh, refresh_rate

    def render_metrics(self, metrics: Dict[str, Any]):
        """Render key metrics."""
        st.subheader("📊 System Metrics")

        col1, col2, col3, col4, col5 = st.columns(5)

        with col1:
            st.metric(
                "Total Events",
                f"{metrics['total_events']:,}",
                delta=(
                    f"+{metrics['recent_events_5m']}"
                    if metrics["recent_events_5m"] > 0
                    else None
                ),
                delta_color="normal",
            )

        with col2:
            st.metric(
                "Last Hour",
                f"{metrics['recent_events_1h']:,}",
                delta=(
                    f"+{metrics['recent_events_5m']}"
                    if metrics["recent_events_5m"] > 0
                    else None
                ),
                delta_color="normal",
            )

        with col3:
            st.metric(
                "Sessions",
                metrics.get("unique_sessions", 0),
                delta=None,
                delta_color="normal",
            )

        with col4:
            st.metric("Hook Types", len(metrics["hook_types"]), delta=None)

        with col5:
            st.metric(
                "Active Agents",
                metrics["estimated_active_agents"],
                delta=None,
                delta_color=(
                    "inverse" if metrics["estimated_active_agents"] > 5 else "normal"
                ),
            )

        st.markdown("---")

    def render_hook_types_chart(self, metrics: Dict[str, Any]):
        """Render hook types distribution chart."""
        if not metrics["hook_types"]:
            st.info("📊 No hook events yet")
            return

        # Create bar chart
        hook_data = pd.DataFrame(
            [
                {"Hook Type": hook_type.replace("_", " ").title(), "Count": count}
                for hook_type, count in metrics["hook_types"].items()
            ]
        )

        # Sort by count for better readability
        hook_data = hook_data.sort_values("Count", ascending=True)

        fig = px.bar(
            hook_data,
            y="Hook Type",
            x="Count",
            title="📊 Hook Events Distribution",
            orientation="h",
            color="Count",
            color_continuous_scale="Blues",
            text="Count",
        )

        fig.update_layout(
            showlegend=False,
            height=400,
            title_font_size=16,
            yaxis_title="",
            xaxis_title="Event Count",
        )

        fig.update_traces(textposition="outside")

        st.plotly_chart(fig, use_container_width=True)

    def render_timeline_chart(self, events: List[Dict[str, Any]]):
        """Render events timeline."""
        if not events:
            st.info("⏰ No events to display")
            return

        # Get recent events for timeline
        recent_events = events[-50:] if len(events) > 50 else events

        # Create timeline data with better formatting
        timeline_data = []
        for event in recent_events:
            timeline_data.append(
                {
                    "Time": event["datetime"],
                    "Event Type": event["event_type"].replace("_", " ").title(),
                    "Tool": event.get("tool_name", "Unknown"),
                    "Original Event": event["event_type"],
                }
            )

        df = pd.DataFrame(timeline_data)

        # Create timeline chart with better styling
        fig = px.scatter(
            df,
            x="Time",
            y="Event Type",
            color="Original Event",
            title="⏰ Recent Events Timeline (Last 50 events)",
            hover_data=["Tool"],
            size_max=10,
        )

        fig.update_layout(
            height=400,
            title_font_size=16,
            xaxis_title="Time",
            yaxis_title="",
            showlegend=False,
            yaxis={"categoryorder": "category ascending"},
        )

        fig.update_traces(marker=dict(size=8, opacity=0.7))

        st.plotly_chart(fig, use_container_width=True)

    def render_events_table(self, events: List[Dict[str, Any]]):
        """Render recent events table."""
        if not events:
            st.info("No events to display")
            return

        # Get latest events
        latest_events = events[-100:] if len(events) > 100 else events
        latest_events.reverse()  # Show newest first

        # Prepare table data
        table_data = []
        for event in latest_events:
            # Safely handle command field (might be None)
            command = event.get("command") or ""
            command_display = (
                command[:50] + ("..." if len(command) > 50 else "") if command else ""
            )

            # Safely handle metadata with smart display based on event type
            metadata = event.get("metadata", {})
            event_type = event.get("event_type", "")

            # Smart metadata display based on event type
            if event_type == "prompt_submitted" and "prompt_content" in metadata:
                metadata_display = f"📝 {metadata['prompt_content']}"
            elif event_type == "notification" and "message" in metadata:
                metadata_display = f"🔔 {metadata['message']}"
            elif event_type == "pre_agent_spawn" and "task_description" in metadata:
                task_desc = metadata["task_description"]
                metadata_display = (
                    f"🚀 {task_desc[:60]}{'...' if len(task_desc) > 60 else ''}"
                )
            else:
                # Default metadata display
                metadata_str = str(metadata) if metadata else ""
                metadata_display = (
                    metadata_str[:80] + ("..." if len(metadata_str) > 80 else "")
                    if metadata_str
                    else ""
                )

            # Safely handle file paths
            file_paths = event.get("file_paths", [])
            file_count = (
                len([f for f in file_paths if f and f != "$CLAUDE_FILE_PATHS"])
                if file_paths
                else 0
            )

            # Format session_id for display
            session_id = event.get("session_id", "Unknown")
            session_display = (
                session_id[:8] + "..."
                if session_id and session_id != "Unknown"
                else "Unknown"
            )

            table_data.append(
                {
                    "Time": event["datetime"].strftime("%H:%M:%S"),
                    "Session": session_display,
                    "Event": event["event_type"].replace("_", " ").title(),
                    "Tool": event.get("tool_name", "Unknown"),
                    "Files": file_count,
                    "Command": command_display,
                    "Details": metadata_display,
                }
            )

        df = pd.DataFrame(table_data)

        # Configure column display
        st.dataframe(
            df,
            use_container_width=True,
            height=400,
            column_config={
                "Time": st.column_config.TextColumn("Time", width="small"),
                "Session": st.column_config.TextColumn("Session", width="medium"),
                "Event": st.column_config.TextColumn("Event Type", width="medium"),
                "Tool": st.column_config.TextColumn("Tool", width="small"),
                "Files": st.column_config.NumberColumn("Files", width="small"),
                "Command": st.column_config.TextColumn("Command", width="large"),
                "Details": st.column_config.TextColumn("Details", width="large"),
            },
        )

    def render_agent_activity(self, events: List[Dict[str, Any]]):
        """Render agent activity section."""
        # Filter agent-related events
        agent_events = [
            e
            for e in events
            if e["event_type"] in ["pre_agent_spawn", "post_agent_spawn"]
        ]

        if not agent_events:
            st.info("🤖 No agent activity yet")
            return

        # Agent spawns over time
        spawn_events = [e for e in agent_events if e["event_type"] == "pre_agent_spawn"]

        if spawn_events and len(spawn_events) > 1:
            spawn_times = [e["datetime"] for e in spawn_events]
            spawn_df = pd.DataFrame({"Time": spawn_times, "Spawns": 1})
            spawn_df = spawn_df.set_index("Time").resample("5min").sum().reset_index()

            fig = px.area(
                spawn_df,
                x="Time",
                y="Spawns",
                title="🤖 Agent Spawns Over Time (per 5 min)",
                color_discrete_sequence=["#1f77b4"],
            )

            fig.update_layout(height=300, title_font_size=14, yaxis_title="Spawns")

            st.plotly_chart(fig, use_container_width=True)
        else:
            st.metric("🤖 Agent Spawns", len(spawn_events))

        # Recent agent tasks
        recent_agent_events = agent_events[-5:]
        if recent_agent_events:
            st.markdown("**Recent Agent Tasks:**")
            for i, event in enumerate(reversed(recent_agent_events)):
                task_desc = event.get("metadata", {}).get(
                    "task_description", "No description"
                )
                event_type = (
                    "🚀 Spawn"
                    if event["event_type"] == "pre_agent_spawn"
                    else "✅ Complete"
                )
                time_str = event["datetime"].strftime("%H:%M:%S")

                with st.expander(f"{event_type} at {time_str}", expanded=i == 0):
                    st.write(task_desc[:200] + ("..." if len(task_desc) > 200 else ""))
        else:
            st.info("No recent agent tasks")

    def render_file_activity(self, events: List[Dict[str, Any]]):
        """Render file activity section."""
        # Filter file-related events
        file_events = [
            e
            for e in events
            if e["event_type"] in ["pre_edit", "post_edit"] and e.get("file_paths")
        ]

        if not file_events:
            st.info("📝 No file activity yet")
            return

        # Count file modifications
        file_counts = defaultdict(int)
        for event in file_events:
            for file_path in event.get("file_paths", []):
                if (
                    file_path and file_path != "$CLAUDE_FILE_PATHS"
                ):  # Filter placeholder
                    # Shorten file paths for better display
                    short_path = (
                        file_path.split("/")[-1] if "/" in file_path else file_path
                    )
                    file_counts[short_path] += 1

        if file_counts:
            # Show most edited files
            top_files = sorted(file_counts.items(), key=lambda x: x[1], reverse=True)[
                :8
            ]

            if top_files:
                files_df = pd.DataFrame(top_files, columns=["File", "Edits"])

                fig = px.bar(
                    files_df,
                    x="Edits",
                    y="File",
                    orientation="h",
                    title="📝 Most Edited Files",
                    color="Edits",
                    color_continuous_scale="Greens",
                    text="Edits",
                )

                fig.update_layout(
                    height=300,
                    title_font_size=14,
                    yaxis_title="",
                    yaxis={"categoryorder": "total ascending"},
                )

                fig.update_traces(textposition="outside")

                st.plotly_chart(fig, use_container_width=True)
            else:
                st.metric("📝 Files Edited", len(file_counts))
        else:
            st.info("📝 No valid file paths captured yet")

    def render_sidebar(self, metrics: Dict[str, Any]):
        """Render sidebar with controls and info."""
        st.sidebar.title("🍀 KhiveDev Control")

        # Status
        st.sidebar.subheader("📊 Status")
        st.sidebar.write(
            f"**Log File**: {'✅ Found' if self.hook_log_path.exists() else '❌ Missing'}"
        )
        st.sidebar.write(f"**Events Loaded**: {len(self.events_cache)}")
        st.sidebar.write(
            f"**Last Updated**: {datetime.fromtimestamp(self.last_load_time).strftime('%H:%M:%S') if self.last_load_time else 'Never'}"
        )

        # Session summary
        if metrics.get("sessions"):
            st.sidebar.subheader("🔗 Active Sessions")
            session_list = ["All Sessions"] + [
                f"{sid[:8]}..." for sid in metrics["sessions"].keys()
            ]
            selected_session = st.sidebar.selectbox("Filter by Session:", session_list)

            # Show session details
            if selected_session != "All Sessions":
                full_session_id = None
                for sid in metrics["sessions"].keys():
                    if sid.startswith(selected_session[:8]):
                        full_session_id = sid
                        break
                if full_session_id:
                    session_count = metrics["sessions"][full_session_id]
                    st.sidebar.write(f"**Events**: {session_count}")
        else:
            selected_session = "All Sessions"

        # Hook types summary
        if metrics["hook_types"]:
            st.sidebar.subheader("🪝 Hook Types")
            for hook_type, count in sorted(metrics["hook_types"].items()):
                st.sidebar.write(f"**{hook_type}**: {count}")

        return selected_session

        # Quick actions
        st.sidebar.subheader("⚡ Quick Actions")

        if st.sidebar.button("🧪 Test Edit Hook"):
            # Create a test file edit to trigger hook
            test_file = Path("/tmp/khivedev_test.txt")
            test_file.write_text(f"Test at {datetime.now()}")
            st.sidebar.success("Test file created!")

        if st.sidebar.button("🤖 Test Agent Hook"):
            st.sidebar.info("Use Task tool in main chat to test agent hooks")

        # Settings
        st.sidebar.subheader("⚙️ Settings")
        refresh_rate = st.sidebar.slider("Auto-refresh rate (seconds)", 1, 30, 5)

        return refresh_rate

    def run(self):
        """Main dashboard rendering loop."""
        # Render header
        auto_refresh, header_refresh_rate = self.render_header()

        # Load events
        events = self.load_events()
        metrics = self.get_metrics(events)

        # Render sidebar
        sidebar_refresh_rate = self.render_sidebar(metrics)

        # Use header refresh rate if available, otherwise sidebar
        refresh_rate = (
            header_refresh_rate
            if "header_refresh_rate" in locals()
            else sidebar_refresh_rate
        )

        # Main content
        self.render_metrics(metrics)

        # Charts section
        st.subheader("📈 Analytics")
        col1, col2 = st.columns(2)

        with col1:
            self.render_hook_types_chart(metrics)

        with col2:
            self.render_timeline_chart(events)

        st.markdown("---")

        # Activity sections
        st.subheader("🔍 Activity Overview")
        col1, col2 = st.columns(2)

        with col1:
            self.render_agent_activity(events)

        with col2:
            self.render_file_activity(events)

        st.markdown("---")

        # Recent events table
        st.subheader("📋 Recent Events")
        self.render_events_table(events)

        # Auto-refresh
        if auto_refresh:
            time.sleep(refresh_rate)
            st.rerun()


def main():
    """Main entry point."""
    dashboard = KhiveDevStreamlitDashboard()
    dashboard.run()


if __name__ == "__main__":
    main()
