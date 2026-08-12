# GitHub and Dashboard Links

## Public Repository

- Repository: [github.com/Atticus-glitch/variant-time-machine](https://github.com/Atticus-glitch/variant-time-machine)
- Future Validation Lock commit: [`00f65baffbb3a64f44112aafa79396cca31ed614`](https://github.com/Atticus-glitch/variant-time-machine/commit/00f65baffbb3a64f44112aafa79396cca31ed614)
- [README and current project status](https://github.com/Atticus-glitch/variant-time-machine/blob/main/README.md)
- [Strongest truthful claim](https://github.com/Atticus-glitch/variant-time-machine/blob/main/research/strongest-truthful-claim.md)
- [Future Validation Lock](https://github.com/Atticus-glitch/variant-time-machine/blob/main/research/future-validation-lock.md)
- [Sealed final-test protocol](https://github.com/Atticus-glitch/variant-time-machine/blob/main/research/sealed-final-test-protocol.md)
- [V8 result report](https://github.com/Atticus-glitch/variant-time-machine/blob/main/research/ai-temporal-v8-results.md)
- [V9.1 same-record comparison](https://github.com/Atticus-glitch/variant-time-machine/blob/main/research/v9_1_same-record-comparison.md)
- [Explanation packet](https://github.com/Atticus-glitch/variant-time-machine/tree/main/application_packet/variant_time_machine)

Only the repository's public visibility has been verified. The dashboard is local software in the repository, not a hosted public website.

## Start the Local Dashboard

Run from the repository root with the documented Python 3.12 environment:

```bash
.venv312/bin/python scripts/start_dashboard.py --no-browser
```

The documented Python 3.14 fallback is:

```bash
.venv/bin/python scripts/start_dashboard.py --no-browser
```

The fallback is not the required reproducible Python 3.12 environment.

## Local Routes

After the local server starts, these routes are available on its local address:

- `/` - current project status
- `/overview.html` - plain-language overview
- `/model_versions.html` - frozen model history
- `/v9_results.html` - V9.1 internal-development result
- `/v9_tradeoff.html` - V8 and V9.1 tradeoff
- `/research_timeline.html` - research and planning timeline
- `/application_packet/thirty_second_explanation.md` - 30-second explanation
- `/application_packet/three_minute_explanation.md` - 3-minute explanation
- `/application_packet/judge_q_and_a.md` - judge questions and answers

These route paths are navigation references, not public URLs. Someone viewing the GitHub repository cannot open them unless they run the dashboard locally.
