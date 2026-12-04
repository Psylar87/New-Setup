-- Ghostty config:56, 58. Matching Rex defaults are intentionally omitted.
rex.bind("cmd+delete", "pane.send_key", { key = "ctrl+k" })
rex.bind("alt+delete", "pane.send_key", { key = "alt+d" })

-- User decision: clear the terminal on cmd+k; session picker on ctrl+alt+s.
rex.bind("cmd+k", "com.superlogical.terminal.clear")
rex.bind("ctrl+alt+s", "session.switch")
