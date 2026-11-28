def print_trace(state) -> None:
    """Pretty-print the multi-agent trace stored on the shared case object."""
    print(f"CASE {state.case_id}  status={state.status}")
    for t in state.trace:
        print(f'{t["step"]:>2}. [{t["agent"]}] {t["tool"]}\n      in : {t["input"]}\n      out: {t["output"]}')
