const vscode = acquireVsCodeApi();

const messages = document.getElementById("messages");
const queryInput = document.getElementById("query");
const status = document.getElementById("status");
const loading = document.getElementById("loading");

const healthButton = document.getElementById("healthButton");
const indexButton = document.getElementById("indexButton");
const searchButton = document.getElementById("searchButton");
const sendButton = document.getElementById("sendButton");

let busy = false;


// Enable or disable controls during requests
function setLoading(active) {

    busy = active;

    loading.hidden = !active;

    healthButton.disabled = active;
    indexButton.disabled = active;
    searchButton.disabled = active;
    sendButton.disabled = active;
    queryInput.disabled = active;
}


// Render a message safely
function addMessage(role, content) {

    const container = document.createElement("div");
    container.className = `message ${role}`;

    const label = document.createElement("div");
    label.className = "message-label";

    label.textContent =
        role === "user" ? "You" :
        role === "error" ? "Error" :
        "CodePilot";

    const body = document.createElement("div");
    body.className = "message-body";
    body.textContent = content;

    container.appendChild(label);
    container.appendChild(body);

    messages.appendChild(container);

    messages.scrollTop = messages.scrollHeight;

    return container;
}


// Send a query to the extension host
function submitQuery(type) {

    const query = queryInput.value.trim();

    if (!query || busy) {
        return;
    }

    addMessage("user", query);

    queryInput.value = "";

    setLoading(true);

    vscode.postMessage({
        type,
        query
    });
}


// Check backend availability
function checkHealth() {

    if (busy) {
        return;
    }

    status.textContent = "Checking backend...";
    status.className = "";

    setLoading(true);

    vscode.postMessage({
        type: "health"
    });
}


// Synchronize repository changes
function indexRepository() {

    if (busy) {
        return;
    }

    addMessage("user", "Index repository");

    setLoading(true);

    vscode.postMessage({
        type: "index"
    });
}


// Render indexing statistics
function renderIndex(data) {

    const content = [
        "Repository synchronization complete.",
        "",
        `Added files: ${data.added_files}`,
        `Modified files: ${data.modified_files}`,
        `Deleted files: ${data.deleted_files}`,
        `Unchanged files: ${data.unchanged_files}`,
        "",
        `Generated embeddings: ${data.generated_embeddings}`,
        `Reused embeddings: ${data.reused_embeddings}`,
        `Deleted chunks: ${data.deleted_chunks}`,
        `Updated metadata: ${data.updated_metadata}`,
        "",
        `Duration: ${data.total_latency.toFixed(2)}s`
    ].join("\n");

    addMessage("assistant", content);
}

// Create a clickable source navigation button.
function createSourceButton(source, label) {
    const button = document.createElement("button");

    button.type = "button";
    button.className = "source-link";
    button.textContent = label;

    // Send source information to the extension host.
    button.addEventListener("click", () => {
        vscode.postMessage({
            type: "openSource",
            source: {
                file_path: source.file_path,
                start_line: source.start_line,
                end_line: source.end_line
            }
        });
    });

    return button;
}


// Render semantic search results
// Display semantic search results.
function renderSearch(data) {
    if (data.results.length === 0) {
        addMessage("assistant", "No search results found.");
        return;
    }

    addMessage(
        "assistant",
        `Found ${data.results.length} code chunks.`
    );

    data.results.forEach((result, index) => {
        const content = [
            `${index + 1}. ${result.symbol_name}`,
            `Similarity: ${result.score.toFixed(3)}`,
            "",
            result.code
        ].join("\n");

        const container = addMessage("assistant", content);

        // Create a clickable file reference.
        const label =
            `${result.file_path}:` +
            `${result.start_line}-${result.end_line}`;

        const sourceButton = createSourceButton(result, label);

        container.appendChild(sourceButton);
    });

    messages.scrollTop = messages.scrollHeight;
}


// Render the RAG response
// Display the generated RAG response.
function renderChat(data) {
    const container = addMessage("assistant", data.answer);

    // Identify valid source citations.
    const validCitations = new Set(
        data.citations.valid_citations
    );

    const citedSources = data.sources.filter(
        source => validCitations.has(source.source_id)
    );

    // Display clickable source citations.
    if (citedSources.length > 0) {
        const sources = document.createElement("div");
        sources.className = "sources";

        const heading = document.createElement("div");
        heading.textContent = "Sources";

        sources.appendChild(heading);

        citedSources.forEach(source => {
            const label =
                `[Source ${source.source_id}] ` +
                `${source.file_path}:` +
                `${source.start_line}-${source.end_line}`;

            const sourceButton = createSourceButton(
                source,
                label
            );

            sources.appendChild(sourceButton);
        });

        container.appendChild(sources);
    }

    // Warn about missing or invalid citations.
    if (
        !data.citations.has_citations ||
        data.citations.invalid_citations.length > 0
    ) {
        const warning = document.createElement("div");

        warning.className = "warning";
        warning.textContent =
            "Warning: Missing or invalid source citations.";

        container.appendChild(warning);
    }

    // Display performance metrics.
    const metrics = document.createElement("div");

    metrics.className = "metrics";

    metrics.textContent =
        `Retrieved: ${data.metrics.retrieved_chunks} | ` +
        `Relevant: ${data.metrics.relevant_chunks} | ` +
        `Time: ${data.metrics.total_latency.toFixed(2)}s`;

    container.appendChild(metrics);

    messages.scrollTop = messages.scrollHeight;
}


// Handle responses from the extension host
window.addEventListener("message", event => {

    const message = event.data;

    switch (message.type) {

        case "loading":
            setLoading(message.active);
            break;

        case "healthResponse":

            const healthy =
                message.data.status === "healthy";

            status.textContent = healthy
                ? "Backend connected"
                : "Backend unhealthy";

            status.className = healthy
                ? "connected"
                : "disconnected";

            break;

        case "indexResponse":
            renderIndex(message.data);
            break;

        case "searchResponse":
            renderSearch(message.data);
            break;

        case "chatResponse":
            renderChat(message.data);
            break;

        case "error":

            if (status.textContent === "Checking backend...") {

                status.textContent = "Backend disconnected";
                status.className = "disconnected";
            }

            addMessage("error", message.message);

            break;
    }
});


// Register button event handlers
sendButton.addEventListener(
    "click",
    () => submitQuery("chat")
);

searchButton.addEventListener(
    "click",
    () => submitQuery("search")
);

indexButton.addEventListener(
    "click",
    indexRepository
);

healthButton.addEventListener(
    "click",
    checkHealth
);


// Submit on Enter and allow multiline input with Shift+Enter
queryInput.addEventListener("keydown", event => {

    if (event.key === "Enter" && !event.shiftKey) {

        event.preventDefault();

        submitQuery("chat");
    }
});


// Check backend availability when the sidebar loads
checkHealth();