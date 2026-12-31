import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import type { SessionSummary } from "../api/sessions";
import { Sidebar } from "./Sidebar";

afterEach(cleanup);

function renderSidebar(session: Partial<SessionSummary>) {
  const onDeleteSession = vi.fn();
  render(
    <Sidebar
      activeSection="home"
      sessions={[
        {
          id: 7,
          title: "28 Dec, 23:59",
          topic: null,
          started_at: "2026-12-28T22:59:00Z",
          ended_at: null,
          minutes_active: null,
          message_count: 0,
          ...session,
        },
      ]}
      activeSessionId={7}
      onSelectSection={() => {}}
      onNewSession={() => {}}
      onSelectSession={() => {}}
      onDeleteSession={onDeleteSession}
    />,
  );
  fireEvent.click(screen.getByRole("button", { name: "Delete conversation 28 Dec, 23:59" }));
  return onDeleteSession;
}

test("test_delete_chat_when_empty_deletes_without_asking", () => {
  // Arrange, Act
  const onDeleteSession = renderSidebar({});

  // Assert
  expect(onDeleteSession).toHaveBeenCalledWith(7);
  expect(screen.queryByText("Delete this chat?")).toBeNull();
});

test.each([{ message_count: 2 }, { topic: "sport" }])(
  "test_delete_chat_when_it_has_content_asks_first (%o)",
  (session) => {
    // Arrange, Act
    const onDeleteSession = renderSidebar(session);

    // Assert
    expect(onDeleteSession).not.toHaveBeenCalled();
    expect(screen.getByText("Delete this chat?")).toBeVisible();
  },
);

test("test_sidebar_when_rendered_shows_british_flag_instead_of_level_badge", () => {
  // Arrange, Act
  renderSidebar({});

  // Assert
  expect(screen.getByRole("img", { name: "British English" })).toBeInTheDocument();
  expect(screen.queryByText("B2 First")).toBeNull();
});

test.each([
  ["home", "bg-red-600", "text-white"],
  ["review", "bg-white", "text-red-600"],
] as const)(
  "test_review_badge_when_section_is_%s_uses_flag_red (%s, %s)",
  (activeSection, background, text) => {
    // Arrange, Act
    render(
      <Sidebar
        activeSection={activeSection}
        sessions={[]}
        activeSessionId={null}
        dueCount={11}
        onSelectSection={() => {}}
        onNewSession={() => {}}
        onSelectSession={() => {}}
        onDeleteSession={() => {}}
      />,
    );

    // Assert
    expect(screen.getByText("11")).toHaveClass(background, text);
  },
);
