B="irradiated d-butanol (Dec 2025, 13th/15th)"
S="/usr/bin/python3 sim_stream.py"
$S val/but_nominal.jsonl --material "$B" --seed 11 &
$S val/nd3_nominal.jsonl --material "deuterated ammonia (Dec 2024)" --seed 12 &
$S val/but_detuned.jsonl --material "$B" --diode-dac 0.5 --seed 13 &
$S val/but_phase9deg.jsonl --material "$B" --phase-dac 0.05 --seed 14 &
$S val/but_field+30k.jsonl --material "$B" --field-offset-mhz 0.03 --seed 15 &
$S val/but_noise4x.jsonl --material "$B" --noise-x 4 --seed 16 &
$S val/but_drift.jsonl --material "$B" --drift-v-per-h 0.002 --seed 17 &
$S val/but12th_nominal.jsonl --material "irradiated d-butanol (Dec 2025, 12th)" --seed 18 &
$S val/propanediol.jsonl --material "trityl-doped d-propanediol (Oct 2021)" --seed 19 &
$S val/but_negP.jsonl --material "$B" --pinf -0.35 --seed 20 &
$S val/but_wide.jsonl --material "$B" --mod-khz 800 --seed 21 &
wait
