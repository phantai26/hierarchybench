# Run the main phase 1 experiment for ONE model (all datasets, in priority order).
# Example: powershell -File run_core.ps1 cli_gpt_luna 3
param([string]$Model, [int]$Workers = 3)
Set-Location $PSScriptRoot
$out = "results/raw_$Model.jsonl"
$sets = @(
  @("data/questions.csv", ""),
  @("data/culture_3lang.csv", ""),
  @("data/mkqa_3lang.csv", "--limit 30"),
  @("data/belebele_3lang.csv", "--limit 20"),
  @("data/ays_en_replication.csv", "--limit 30")
)
foreach ($s in $sets) {
  $extra = if ($s[1]) { $s[1].Split(" ") } else { @() }
  python run_experiment.py --models $Model --data $s[0] --out $out --workers $Workers --yes @extra
}
"=== DONE $Model ==="

