B="irradiated d-butanol (Dec 2025, 13th/15th)"
S="/usr/bin/python3 sim_stream.py"
M="--mod-khz 200"
mkdir -p val200
$S val200/but_nominal.jsonl --material "$B" --seed 11 $M &
$S val200/nd3_nominal.jsonl --material "deuterated ammonia (Dec 2024)" --seed 12 $M &
$S val200/but_detuned.jsonl --material "$B" --diode-dac 0.5 --seed 13 $M &
$S val200/but_phase9deg.jsonl --material "$B" --phase-dac 0.05 --seed 14 $M &
$S val200/but_field+30k.jsonl --material "$B" --field-offset-mhz 0.03 --seed 15 $M &
$S val200/but_noise4x.jsonl --material "$B" --noise-x 4 --seed 16 $M &
$S val200/but_drift.jsonl --material "$B" --drift-v-per-h 0.002 --seed 17 $M &
$S val200/but12th_nominal.jsonl --material "irradiated d-butanol (Dec 2025, 12th)" --seed 18 $M &
$S val200/propanediol.jsonl --material "trityl-doped d-propanediol (Oct 2021)" --seed 19 $M &
$S val200/but_negP.jsonl --material "$B" --pinf -0.35 --seed 20 $M &
$S val200/but_250k.jsonl --material "$B" --mod-khz 250 --seed 21 &
wait
