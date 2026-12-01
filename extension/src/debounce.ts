import * as vscode from "vscode";

export function debounce(
    delay: number,
    token: vscode.CancellationToken
): Promise<boolean> {

    return new Promise((resolve) => {

        if (token.isCancellationRequested) {
            resolve(false);
            return;
        }

        // Wait before allowing inference
        const timer = setTimeout(() => {
            subscription.dispose();
            resolve(true);
        }, delay);

        // Cancel the waiting period
        const subscription = token.onCancellationRequested(() => {
            clearTimeout(timer);
            subscription.dispose();
            resolve(false);
        });
    });
}