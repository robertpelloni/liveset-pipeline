$ErrorActionPreference = 'Continue'
$segDir = 'C:\BobbiWatch\segments'
$outDir = 'C:\BobbiWatch\songid_wavs'
$durs = @{}
Import-Csv (Join-Path $outDir 'durations.csv') -Header name,dur,mid | ForEach-Object { $durs[$_.name] = [double]$_.dur }
foreach ($n in $durs.Keys) {
    $src = Join-Path $segDir "$n.mkv"
    $dst = Join-Path $outDir "${n}_p60.wav"
    if (Test-Path $dst) { continue }
    $start = [math]::Min($durs[$n] / 2 - 12.5 + 60, $durs[$n] - 25.5)
    & ffmpeg -v error -ss $start -i $src -t 25 -ac 1 -ar 16000 -y $dst
    Write-Output "p60 $n start=$([math]::Round($start,1))"
}
Write-Output 'P60_DONE'
