// Use the same API as the single route view. Preserve the results when a
// user returns from inspecting a route, but never mix different scenarios.
(() => {
  const dialog = document.getElementById("comparison");
  const rows = document.getElementById("comparisonRows");
  const status = document.getElementById("comparisonStatus");
  const run = document.getElementById("runComparison");
  const depth = document.getElementById("includeDepth");
  const depthNames = ["DFS", "Iterative Deepening DFS"];
  const fast = Array.from(algorithmSelect.options, option => option.value)
    .filter(name => !depthNames.includes(name));

  let snapshot = null;
  let batch = null;
  let baseline = null;

  function updateButton() {
    run.textContent = batch ? "Dừng chờ" : "Chạy " + (depth.checked ? fast.length + 2 : fast.length) + " thuật toán";
    depth.disabled = Boolean(batch);
  }

  function stop() {
    if (!batch) return;
    batch.abort();
    batch = null;
    status.textContent = "Đã dừng chờ. Truy vấn đang xử lý có thể vẫn chạy trên máy chủ.";
    updateButton();
  }

  const number = (n, digits) => n.toLocaleString("vi-VN", {
    minimumFractionDigits: digits, maximumFractionDigits: digits
  });

  function showRow(name, data, message) {
    const row = rows.insertRow();
    const heading = document.createElement("th");
    heading.scope = "row";
    heading.textContent = name;
    row.append(heading);
    if (message) {
      const cell = row.insertCell();
      cell.colSpan = 6;
      cell.textContent = message;
      return;
    }
    const base = baseline;
    const gap = base > 0 && data.path ? 100 * (data.cost_with_factors / base - 1) : null;
    row.insertCell().textContent = data.path ? number(data.real_distance, 1) : "—";
    row.insertCell().textContent = data.path ? number(data.cost_with_factors, 2) : "—";
    row.insertCell().textContent = gap === null ? "—" : number(Math.abs(gap) < 1e-8 ? 0 : gap, 2) + "%";
    row.insertCell().textContent = data.explored_nodes.length;
    row.insertCell().textContent = number(data.runtime_ms, 3);
    const action = row.insertCell();
    if (!data.path) {
      action.textContent = "Không có đường";
      return;
    }
    const view = document.createElement("button");
    view.textContent = "Xem";
    view.setAttribute("aria-label", "Xem lộ trình " + name);
    view.onclick = () => {
      stop();
      dialog.close();
      algorithmSelect.value = name;
      drawPath(data, name, false);
    };
    action.append(view);
  }

  async function compare() {
    const controller = new AbortController();
    batch = controller;
    updateButton();
    const names = depth.checked ? [...fast, ...depthNames] : fast;
    const scenario = JSON.parse(snapshot);
    baseline = null;
    rows.replaceChildren();
    let failures = 0;
    for (const name of names) {
      status.textContent = "Đang chạy " + name + " · " + (rows.rows.length + 1) + "/" + names.length;
      try {
        const data = await requestRoute(scenario, name, controller.signal);
        if (controller.signal.aborted) return;
        if (name === "Dijkstra") baseline = data.cost_with_factors;
        showRow(name, data);
      } catch (err) {
        if (controller.signal.aborted) return;
        failures++;
        showRow(name, null, err.message);
      }
    }
    batch = null;
    status.textContent = failures
      ? "Có " + failures + " truy vấn bị lỗi. Xem chi tiết trong bảng."
      : "Đã chạy " + names.length + " thuật toán trên cùng điều kiện đường đi.";
    updateButton();
  }

  depth.addEventListener("change", updateButton);
  run.addEventListener("click", () => batch ? stop() : compare());
  document.getElementById("closeComparison").onclick = () => dialog.close();
  dialog.addEventListener("close", stop);
  document.getElementById("compareRoutes").onclick = () => {
    const scenario = routeScenario();
    if (!scenario) {
      displayPathfindingError("Hãy chọn hai điểm trên bản đồ để so sánh.");
      return;
    }
    cancelRouteRequest();
    const key = JSON.stringify(scenario);
    if (snapshot !== key) {
      snapshot = key;
      rows.replaceChildren();
      depth.checked = false;
      status.textContent = "Chọn nhóm thuật toán rồi bấm Chạy để bắt đầu.";
      document.getElementById("comparisonRoute").textContent =
        "Từ đỉnh " + scenario.start + " đến đỉnh " + scenario.end;
    }
    updateButton();
    dialog.showModal();
  };
  document.getElementById("guestResetButton").addEventListener("click", () => { snapshot = null; });
  roleToggle.addEventListener("change", () => { snapshot = null; });
})();
