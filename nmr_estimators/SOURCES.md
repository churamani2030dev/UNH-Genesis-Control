# Sources of the companion estimators

| Estimator | Source of truth | Version here |
|---|---|---|
| V4.4 (physics fit), `v44/` | churamani2030dev/genesis_integrate (private), commit 44ae762 | vendored copy: `v43_online/`, `config/`, `tools/live_plot.py`, `tests/` (fork copy differs only in: live_plot.py lower-panel label says V4.4 and its y-axis scales to the data; test_calibrate.py skips the test that needs recorded UNH data) |
| UNH AI (simulation-trained networks) | churamani2030dev/genesis_mission_phase_I (public); v1.7.0 vendored in `nmr_estimators/ai_pkg` | installed from `nmr_estimators/ai_pkg` (`requirements-ai.txt`) |

Change the estimators in their source repositories, then update the copy or tag here.
No real UNH sweep data or per-sweep results are included.
