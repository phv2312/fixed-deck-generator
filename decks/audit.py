from decks import limits


def report() -> str:
    caps = {n: v for n, v in vars(limits).items() if isinstance(v, limits.Cap)}
    return "\n".join(
        [
            "Caps (the defaults; some DECKS_* settings change them)",
            *[f"{name} = {cap.value}: {cap.reason}" for name, cap in caps.items()],
        ]
    )


if __name__ == "__main__":
    print(report())
