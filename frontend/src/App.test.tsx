import { render, screen } from "@testing-library/react";

import App from "./App";

test("test_app_shell_when_rendered_displays_heading", () => {
  // Arrange
  render(<App />);

  // Act
  const heading = screen.getByRole("heading", { name: "Open English Teacher" });

  // Assert
  expect(heading).toBeVisible();
});
