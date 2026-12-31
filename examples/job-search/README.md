# Job-search team

This example wires a coordinator to three specialists:

| Agent | Job |
| --- | --- |
| `job-coordinator` | Plans the search, stores constraints, delegates |
| `listings` | Finds and screens openings |
| `resume` | Scores fit against local resume notes |
| `outreach` | Drafts recruiter messages |

## Run it

```bash
# from the repo root, with Ollama serving a tool-capable model
oas chat --agent job-coordinator --agents-dir config/agents/job-search
```

Try:

```
Remember that I want remote C# / .NET architect roles, US hours, no relocation.
Find three matching listings and draft a short note for the best one.
```

The coordinator should write the preference to memory, ask `listings` to search,
ask `resume` to assess fit, and ask `outreach` for a draft. Sending the note
requires approval.

## Files

- Personas: `config/agents/job-search/`
- Skill: `skills/job-search.md`
- Optional routine: `weekday-job-scan` in `config/routines.yaml` (disabled by default)
