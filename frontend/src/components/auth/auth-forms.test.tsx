import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { registerAccount } from "@/lib/api-client";
import { RegisterForm } from "./auth-forms";

vi.mock("next/link", () => ({
  default: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
}));
vi.mock("@/lib/api-client", () => ({ registerAccount: vi.fn() }));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("account registration", () => {
  it("shows immediate sign-in readiness without mentioning verification email", async () => {
    vi.mocked(registerAccount).mockResolvedValue({
      message: "Account created. You can sign in now.",
    } as Awaited<ReturnType<typeof registerAccount>>);
    render(<RegisterForm />);
    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "new@example.com" },
    });
    fireEvent.change(screen.getByLabelText(/^Password/), {
      target: { value: "Long-enough-test-password-42" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect((await screen.findByRole("status")).textContent).toContain("You can sign in now");
    expect(screen.queryByText(/verification|check email/i)).toBeNull();
  });
});
