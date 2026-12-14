<!-- plotly-cloud:dash-app-dev:start -->
## Seeing this Dash app while you build it

Install `dash[testing]` and a browser driver (Chrome + chromedriver). Use the `dash_duo`
pytest fixture as your eyes on the running app — it starts/stops the server, clicks, types,
reads the browser console, and screenshots the rendered UI. It's faster and cleaner than
driving a separate browser via Playwright or a browser MCP.

Prerequisites:

    uv add --dev "dash[testing]" pytest
    # plus Chrome + chromedriver on PATH (webdriver-manager can fetch one); run headless

Write a throwaway test and run it headless to inspect the app:

    # test_scratch.py
    from app import app  # your Dash app object

    def test_look(dash_duo):
        dash_duo.start_server(app)                     # starts + auto-stops the server
        dash_duo.wait_for_element("#name")             # wait, never sleep
        dash_duo.find_element("#name").send_keys("Ada")
        dash_duo.wait_for_text_to_equal("#greeting", "Hello, Ada!")
        dash_duo.driver.save_screenshot("look.png")    # then read look.png
        assert dash_duo.get_logs() == []               # no console errors

    uv run pytest test_scratch.py --headless -xvs

Most useful `dash_duo` APIs:

- `dash_duo.start_server(app)` — launch the app (auto-stopped at teardown).
- `dash_duo.find_element(sel)` / `find_elements(sel)` — locate by CSS selector; then
  `.click()` / `.send_keys("text")` to interact.
- `dash_duo.wait_for_element(sel)`, `dash_duo.wait_for_text_to_equal(sel, text)`,
  `dash_duo.wait_for_element_by_css_selector(sel)` — synchronize with these helpers.
- `dash_duo.driver.save_screenshot("path.png")` — screenshot the rendered UI.
- `dash_duo.percy_snapshot("name")` — visual snapshot when Percy is configured.
- `dash_duo.get_logs()` — browser console logs (clientside JS errors).
- `dash_duo.server_url` — the running app's base URL.

Guardrails: use `dash_duo.wait_for_*` helpers to synchronize — never a raw
`until(find_element...)`, which flakes on re-renders. Run headless outside interactive
debugging. Promote useful scratch tests into the real suite; delete the rest.
<!-- plotly-cloud:dash-app-dev:end -->
