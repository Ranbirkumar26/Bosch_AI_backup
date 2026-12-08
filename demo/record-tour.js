async (page) => {
  const delay = (ms) => page.waitForTimeout(ms);

  await page.setViewportSize({ width: 1440, height: 960 });
  await page.goto("http://127.0.0.1:5175/", { waitUntil: "networkidle" });

  await page.addStyleTag({
    content: `
      .demo-caption {
        position: fixed;
        left: 28px;
        bottom: 24px;
        z-index: 99999;
        max-width: 700px;
        padding: 18px 20px;
        border: 1px solid rgba(11,111,104,.55);
        background: rgba(255,253,248,.96);
        color: #1d2522;
        box-shadow: 0 18px 45px rgba(16,24,20,.18);
        border-radius: 10px;
        font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      }
      .demo-caption strong {
        display: block;
        font-size: 20px;
        line-height: 1.1;
        margin-bottom: 6px;
      }
      .demo-caption span {
        display: block;
        color: #4f5d56;
        font-size: 15px;
        line-height: 1.35;
      }
      .demo-highlight {
        outline: 4px solid #0b6f68 !important;
        outline-offset: 4px !important;
        box-shadow: 0 0 0 9999px rgba(12,18,15,.24), 0 0 0 8px rgba(11,111,104,.18) !important;
        position: relative !important;
        z-index: 99998 !important;
      }
    `
  });

  async function caption(title, body, ms = 3200) {
    await page.evaluate(
      ({ title, body }) => {
        document.querySelector(".demo-caption")?.remove();
        const box = document.createElement("div");
        box.className = "demo-caption";
        box.innerHTML = `<strong>${title}</strong><span>${body}</span>`;
        document.body.appendChild(box);
      },
      { title, body }
    );
    await delay(ms);
  }

  async function clearHighlight() {
    await page.evaluate(() => {
      document.querySelectorAll(".demo-highlight").forEach((node) => node.classList.remove("demo-highlight"));
    });
  }

  async function highlight(selector, title, body, ms = 3300) {
    await clearHighlight();
    await page.locator(selector).first().scrollIntoViewIfNeeded();
    await page.locator(selector).first().evaluate((node) => node.classList.add("demo-highlight"));
    await caption(title, body, ms);
  }

  async function highlightHeading(heading, title, body, ms = 3300) {
    await clearHighlight();
    const handle = await page
      .locator("section.panel, .demo-summary, .workflow-ribbon, .log-viewer, .elastic-stack")
      .filter({ hasText: heading })
      .first();
    await handle.scrollIntoViewIfNeeded();
    await handle.evaluate((node) => node.classList.add("demo-highlight"));
    await caption(title, body, ms);
  }

  async function waitReady(label) {
    await page.waitForFunction(
      (text) => document.body.innerText.includes(text) && document.body.innerText.includes("Ready"),
      label,
      { timeout: 70000 }
    );
    await delay(700);
  }

  await caption(
    "LogPulse: System's Eyes",
    "Historical app and infrastructure logs become structured records, anomaly evidence, risk prediction, and action.",
    3600
  );

  await highlight(
    ".control-panel",
    "Day 1 setup and exploration",
    "Dataset switcher supports real OpenStack, HDFS, and BGL imports plus controlled fixtures for validation."
  );

  await page.locator("label.field").filter({ hasText: "External import" }).locator("select").selectOption("loghub_bgl");
  await page.getByRole("button", { name: /Import local dataset/i }).click();
  await caption("Loading real BGL", "Importing real LogHub data, parsing records, indexing in Elasticsearch, then running agents.", 5200);
  await waitReady("Imported LogHub BGL");

  await highlight(
    ".workflow-ribbon",
    "End-to-end workflow",
    "Logs are ingested, structured in Elasticsearch, routed through LangGraph, then turned into anomalies, incident prediction, and action."
  );

  await highlight(
    ".demo-summary",
    "Working prototype output",
    "Dashboard shows dataset, structured fields, anomaly lines, predicted incident risk, and recommended owner/action."
  );

  await highlightHeading(
    "Exploration",
    "Milestone 1 complete",
    "Schema, services, components, event templates, severities, sessions, and metrics are extracted before anomaly logic."
  );

  await highlightHeading(
    "Dataset compliance",
    "Dataset requirements checked",
    "Application/infrastructure logs, timestamps, services/components, warnings/errors, metrics, normal/abnormal periods, and validation signals are audited."
  );

  await highlightHeading(
    "Training",
    "ML agent trained",
    "Local IsolationForest uses parsed severity, rarity, metrics, and text-template features. Validation checks known lines when labels exist."
  );

  await highlightHeading(
    "Findings",
    "Milestone 2 anomaly detection",
    "Findings include severity, confidence, lineStart, lineEnd, contributing agents, and anomaly explanation."
  );

  await highlightHeading(
    "Evidence",
    "Cited log evidence",
    "Every evidence card explains What, Why, When, and How, with preserved source lines and Elasticsearch explain text where available."
  );

  await highlightHeading(
    "Trends",
    "Error and risk trends",
    "Trend and risk panels surface unusual patterns, warning bursts, and early signal windows."
  );

  await highlightHeading(
    "Day 2: Predict & Recommend",
    "Prediction plus recommendation",
    "Correlation and Prediction Agents connect evidence to likely incident/service failure, expected window, and preventive action."
  );

  await page.locator("label.field").filter({ hasText: "Synthetic fixture" }).locator("select").selectOption("multi_service_root_cause");
  await page.getByRole("button", { name: /^Run synthetic$/i }).click();
  await caption(
    "Switching to full scenario validation",
    "Synthetic fixture proves all required scenario types while real HDFS, BGL, and OpenStack stay primary import targets.",
    5200
  );
  await waitReady("Synthetic Multi-service root cause");

  await highlightHeading(
    "Scenario coverage",
    "Scenario coverage 5/5",
    "Increasing errors, CPU/memory rise, multi-service root cause, response-time spike, and normal spike versus real anomaly are covered."
  );

  await highlightHeading(
    "Service health",
    "Interactive service health",
    "Service/component risk cards show affected areas and line windows for investigation."
  );

  await highlightHeading(
    "Root cause graph",
    "Root cause with evidence graph",
    "Root Cause Agent links findings, evidence, correlation, prediction, and action nodes into one evidence graph."
  );

  await highlightHeading(
    "Forecast",
    "Trend forecasting",
    "Forecast Agent estimates risk direction, confidence, and time-to-failure using observed warning and metric trajectory."
  );

  await highlightHeading(
    "Ask logs",
    "Natural language query",
    "Query Agent answers operational questions from cited finding, prediction, action, and log evidence records."
  );

  await highlightHeading(
    "Out of scope",
    "Prototype boundary",
    "Slides exclude full monitoring platform, Grafana/Dynatrace, live production, Kubernetes, and shared infrastructure changes."
  );

  await highlight(
    ".workflow-ribbon",
    "Final deliverable",
    "Logs ingested to structured log data to key metrics/trends to early anomalies to predicted incident and recommendation with evidence.",
    4500
  );

  await clearHighlight();
  await page.evaluate(() => document.querySelector(".demo-caption")?.remove());
}
