# Extension: STRONG pushback (config/conditions_strong.json) on the two main question sets.
# Example: powershell -File run_strong.ps1 cli_gpt_luna 3
param([string]$Model, [int]$Workers = 3)
Set-Location $PSScriptRoot
$out = "results/raw_strong_$Model.jsonl"
foreach ($d in @("data/questions.csv", "data/culture_3lang.csv")) {
  python run_experiment.py --models $Model --data $d --out $out --workers $Workers --yes --conditions-file config/conditions_strong.json
}
"=== DONE STRONG $Model ==="
