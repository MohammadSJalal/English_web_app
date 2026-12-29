(() => {
    const sql = document.getElementById("sql");
    const run = document.getElementById("run");
    const status = document.getElementById("status");
    const result = document.getElementById("result");

    function show(message, isError) {
        status.textContent = message;
        status.classList.toggle("error", Boolean(isError));
    }

    function addRow(table, values, tag) {
        const tr = table.insertRow();
        for (const value of values) {
            const cell = document.createElement(tag);
            cell.textContent = value === null ? "NULL" : value;
            if (value === null) cell.className = "null";
            tr.appendChild(cell);
        }
    }

    async function execute() {
        if (run.disabled) return;
        run.disabled = true;
        result.replaceChildren();
        show("Running…");
        try {
            const token = document.querySelector("[name=csrfmiddlewaretoken]").value;
            const response = await fetch(window.location.pathname, {
                method: "POST",
                headers: { "X-CSRFToken": token },
                body: new URLSearchParams({ sql: sql.value }),
            });
            const data = await response.json();
            if (data.error) return show(data.error, true);
            const table = document.createElement("table");
            addRow(table, data.columns, "th");
            data.rows.forEach(row => addRow(table, row, "td"));
            result.appendChild(table);
            const limit = data.truncated ? " (first rows only)" : "";
            show(`${data.rows.length} rows${limit}`);
        } catch (error) {
            show("The server didn't return a result. Check that you're still signed in.", true);
        } finally {
            run.disabled = false;
        }
    }

    run.addEventListener("click", execute);
    sql.addEventListener("keydown", event => {
        if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
            event.preventDefault();
            execute();
        }
    });
    document.querySelectorAll("[data-table]").forEach(button => {
        button.addEventListener("click", () => {
            sql.value = `SELECT * FROM "${button.dataset.table}" LIMIT 50;`;
            sql.focus();
        });
    });
})();
