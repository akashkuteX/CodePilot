import * as vscode from "vscode";

export class ChatViewProvider
    implements vscode.WebviewViewProvider {

    // Identifier declared in package.json
    public static readonly viewType = "codepilot.chatView";

    // Initialize the sidebar when VS Code requests it
    public resolveWebviewView(
        webviewView: vscode.WebviewView
    ): void {

        webviewView.webview.html = this.getHtml();
    }

    // Generate the initial sidebar interface
    private getHtml(): string {

        return `
            <!DOCTYPE html>
            <html lang="en">
            <head>
                <meta charset="UTF-8">
                <meta name="viewport"
                      content="width=device-width, initial-scale=1.0">
                <meta http-equiv="Content-Security-Policy"
                      content="default-src 'none';">
                <title>CodePilot</title>
            </head>
            <body>
                <h2>CodePilot</h2>

                <p>Your local AI coding assistant.</p>

                <p>Extension initialized successfully.</p>
            </body>
            </html>
        `;
    }
}