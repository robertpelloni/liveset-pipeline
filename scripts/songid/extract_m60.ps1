$ErrorActionPreference = 'Continue'
$segDir = 'C:\BobbiWatch\segments'
$outDir = 'C:\BobbiWatch\songid_wavs'
$names = @(
'2026-12-12 20-30-26','2026-12-12 20-40-28','2026-12-12 20-55-28','2026-12-12 21-00-28',
'2026-12-12 21-52-37','2026-12-12 21-57-46','2026-12-12 22-03-02','2026-12-12 22-29-42',
'2026-12-12 22-46-50','2026-12-12 22-53-10','2026-12-12 23-10-49','2026-12-12 23-17-01',
'2026-12-12 23-22-47','2026-12-12 23-40-58','2026-12-12 23-50-59')
foreach ($n in $names) {
    $src = Join-Path $segDir "$n.mkv"
    $dst = Join-Path $outDir "${n}_m60.wav"
    if (Test-Path $dst) { continue }
    & ffmpeg -v error -ss 78 -i $src -t 25 -ac 1 -ar 16000 -y $dst
    Write-Output "m60 $n"
}
Write-Output 'M60_DONE'
