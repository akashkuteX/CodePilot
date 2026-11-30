import * as vscode from "vscode";
import { randomBytes } from "node:crypto";
import { ApiClient } from "./apiClient";
import { HostMessage, OpenSourceRequest } from "./types";
import { openSource } from "./sourceNavigator";

export class ChatViewProvider implements vscode.WebviewViewProvider {

    public static readonly viewType = "codepilot.chatView";

    private busy = false;

    constructor(
        private readonly extensionUri: vscode.Uri,
        private readonly apiClient: ApiClient
    ) {}

    // Initialize the webview.
    public resolveWebviewView(
        webviewView: vscode.WebviewView
    ): void {

        const webview = webviewView.webview;

        webview.options = {
            enableScripts: true,
            localResourceRoots: [
                vscode.Uri.joinPath(this.extensionUri, "media")
            ]
        };

        // Listen for messages from the webview.
        const subscription = webview.onDidReceiveMessage(
            async (message: unknown) => {
                await this.handleMessage(webview, message);
            }
        );

        // Clean up the listener when the view is disposed.
        webviewView.onDidDispose(() => {
            subscription.dispose();
        });

        webview.html = this.getHtml(webview);
    }

    // Send a typed message to the webview.
    private async sendMessage(
        webview: vscode.Webview,
        message: HostMessage
    ): Promise<void> {

        await webview.postMessage(message);
    }

    // Handle incoming webview messages.
    private async handleMessage(
        webview: vscode.Webview,
        rawMessage: unknown
    ): Promise<void> {

        // Validate the incoming message.
        if (
            typeof rawMessage !== "object" ||
            rawMessage === null
        ) {
            return;
        }

        const message = rawMessage as {
            type?: unknown;
            query?: unknown;
            source?: unknown;
        };

        // Handle source navigation independently.
        if (message.type === "openSource") {

            try {

                if (
                    typeof message.source !== "object" ||
                    message.source === null
                ) {
                    throw new Error("Invalid source information.");
                }

                await openSource(
                    message.source as OpenSourceRequest
                );

            } catch (error) {

                await this.sendMessage(webview, {
                    type: "error",
                    message: error instanceof Error
                        ? error.message
                        : "Unable to open source file."
                });
            }

            return;
        }

        // Reject unsupported message types.
        if (
            message.type !== "health" &&
            message.type !== "index" &&
            message.type !== "search" &&
            message.type !== "chat"
        ) {
            return;
        }

        // Prevent simultaneous backend requests.
        if (this.busy) {
            return;
        }

        this.busy = true;

        try {

            await this.sendMessage(webview, {
                type: "loading",
                active: true
            });

            switch (message.type) {

                // Check backend connectivity.
                case "health": {

                    const data = await this.apiClient.health();

                    await this.sendMessage(webview, {
                        type: "healthResponse",
                        data
                    });

                    break;
                }

                // Synchronize the repository index.
                case "index": {

                    const data = await this.apiClient.index();

                    await this.sendMessage(webview, {
                        type: "indexResponse",
                        data
                    });

                    break;
                }

                case "search":
                case "chat": {

                    // Validate the user query.
                    if (
                        typeof message.query !== "string" ||
                        !message.query.trim() ||
                        message.query.trim().length > 4000
                    ) {
                        throw new Error("Invalid query.");
                    }

                    const query = message.query.trim();

                    // Execute semantic search.
                    if (message.type === "search") {

                        const data = await this.apiClient.search(query);

                        await this.sendMessage(webview, {
                            type: "searchResponse",
                            data
                        });

                    } else {

                        // Execute the RAG pipeline.
                        const data = await this.apiClient.chat(query);

                        await this.sendMessage(webview, {
                            type: "chatResponse",
                            data
                        });
                    }

                    break;
                }
            }

        } catch (error) {

            // Forward errors to the webview.
            await this.sendMessage(webview, {
                type: "error",
                message: error instanceof Error
                    ? error.message
                    : "Unexpected extension error."
            });

        } finally {

            // Restore the interface after processing.
            this.busy = false;

            await this.sendMessage(webview, {
                type: "loading",
                active: false
            });
        }
    }

    // Generate the webview HTML.
    private getHtml(webview: vscode.Webview): string {

        // Generate a unique nonce for script security.
        const nonce = randomBytes(16).toString("hex");

        const scriptUri = webview.asWebviewUri(
            vscode.Uri.joinPath(
                this.extensionUri,
                "media",
                "main.js"
            )
        );

        const styleUri = webview.asWebviewUri(
            vscode.Uri.joinPath(
                this.extensionUri,
                "media",
                "styles.css"
            )
        );

        return `
            <!DOCTYPE html>
            <html lang="en">

            <head>

                <meta charset="UTF-8">

                <meta
                    name="viewport"
                    content="width=device-width, initial-scale=1.0"
                >

                <meta
                    http-equiv="Content-Security-Policy"
                    content="
                        default-src 'none';
                        style-src ${webview.cspSource};
                        script-src 'nonce-${nonce}';
                    "
                >

                <link rel="stylesheet" href="${styleUri}">

                <title>CodePilot</title>

            </head>

            <body>

                <header>
                    <h2>CodePilot</h2>
                    <p id="status">Checking backend...</p>
                </header>

                <div class="toolbar">

                    <button id="healthButton">
                        Reconnect
                    </button>

                    <button id="indexButton">
                        Index Repository
                    </button>

                </div>

                <div
                    id="messages"
                    role="log"
                    aria-live="polite"
                ></div>

                <div id="loading" hidden>
                    Processing request...
                </div>

                <div class="input-container">

                    <textarea
                        id="query"
                        placeholder="Ask about your codebase..."
                        maxlength="4000"
                    ></textarea>

                    <div class="actions">

                        <button id="searchButton">
                            Search
                        </button>

                        <button id="sendButton">
                            Send
                        </button>

                    </div>

                </div>

                <script
                    nonce="${nonce}"
                    src="${scriptUri}"
                ></script>

            </body>

            </html>
        `;
    }
}