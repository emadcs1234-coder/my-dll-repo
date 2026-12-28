$targets = @(
    "$env:USERPROFILE\Desktop",
    "$env:USERPROFILE\Documents",
    "$env:USERPROFILE\Pictures",
    "$env:USERPROFILE\Downloads"
)
foreach ($dir in $targets) {
    if (Test-Path $dir) {
        Get-ChildItem -Path $dir -Recurse -Filter "*.locked" | ForEach-Object {
            $newName = $_.Name -replace '\.locked$',''
            Rename-Item -Path $_.FullName -NewName $newName -Force
        }
    }
}
Write-Host "Files restored."