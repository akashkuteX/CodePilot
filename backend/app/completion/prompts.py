FIM_PREFIX = "<|fim_prefix|>"
FIM_SUFFIX = "<|fim_suffix|>"
FIM_MIDDLE = "<|fim_middle|>"


def build_fim_prompt(prefix: str, suffix: str) -> str:
    # Combine the surrounding code using FIM tokens
    return (
        FIM_PREFIX
        + prefix
        + FIM_SUFFIX
        + suffix
        + FIM_MIDDLE
    )