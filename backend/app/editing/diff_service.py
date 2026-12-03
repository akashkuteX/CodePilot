from difflib import unified_diff


class DiffService:

    # Generate a unified diff for a file change
    @staticmethod
    def generate(
        file_path: str,
        original_content: str,
        proposed_content: str
    ) -> str:

        original_lines = original_content.splitlines(
            keepends=True
        )

        proposed_lines = proposed_content.splitlines(
            keepends=True
        )

        diff = unified_diff(
            original_lines,
            proposed_lines,
            fromfile=f"a/{file_path}",
            tofile=f"b/{file_path}",
            n=3,
            lineterm="\n"
        )

        # Preserve line boundaries and missing newline markers
        output = []

        for line in diff:
            output.append(line)

            if not line.endswith("\n"):
                output.append(
                    "\n\\ No newline at end of file\n"
                )

        return "".join(output)