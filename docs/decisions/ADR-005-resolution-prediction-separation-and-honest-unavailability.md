# ADR-005: Independent Resolution-Time Prediction Track & Honest Unavailability

- **Status**: Accepted (D01)
- **Context**: Crime classification datasets (`DS_A_CRIME_REPORTS`) lack verified resolution timestamps, and civic 311 datasets are not validated for Indian criminal/cybercrime investigations.
- **Decision**: Maintain an independent `T00`–`T14` prediction track (`feature/resolution-prediction`), separate rule-based SLA deadlines (`M12`) from ML duration predictions (`M11`), prohibit LLM primary numerical prediction or fabricated labels, collect UTC lifecycle timestamps from `D03` onward, and return an explicit `UNAVAILABLE` API state for unsupported domains.
- **Consequences**: Guarantees scientific honesty and safe UI degradation (`PROP-05`) while enabling empirical models once real lifecycle data or validated domain datasets exist.
