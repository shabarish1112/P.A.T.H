param(
    [Parameter(Mandatory)][ValidateSet('Encrypt','Decrypt')][string]$Mode,
    [Parameter(Mandatory)][string]$InputFile,
    [Parameter(Mandatory)][string]$OutputFile,
    [Parameter(Mandatory)][string]$KeyFile
)
$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $OutputFile) { throw 'Output already exists; choose a new path.' }
$header = [Text.Encoding]::ASCII.GetBytes('PATH-BACKUP-AESGCM-1')
if ($Mode -eq 'Encrypt' -and -not (Test-Path -LiteralPath $KeyFile)) {
    [IO.File]::WriteAllBytes($KeyFile, [Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
}
$key = [IO.File]::ReadAllBytes($KeyFile)
if ($key.Length -ne 32) { throw 'Invalid encryption key length.' }
$aes = [Security.Cryptography.AesGcm]::new($key, 16)
try {
    # shortcut: archives are encrypted in memory; use a streaming backup system for multi-gigabyte production backups.
    $inputBytes = [IO.File]::ReadAllBytes($InputFile)
    if ($Mode -eq 'Encrypt') {
        $nonce = [Security.Cryptography.RandomNumberGenerator]::GetBytes(12)
        $tag = [byte[]]::new(16)
        $ciphertext = [byte[]]::new($inputBytes.Length)
        $aes.Encrypt($nonce, $inputBytes, $ciphertext, $tag, $header)
        $stream = [IO.MemoryStream]::new()
        try {
            foreach ($bytes in @($header,$nonce,$tag,$ciphertext)) { $stream.Write($bytes, 0, $bytes.Length) }
            [IO.File]::WriteAllBytes($OutputFile, $stream.ToArray())
        } finally { $stream.Dispose() }
    } else {
        if ($inputBytes.Length -lt ($header.Length + 28)) { throw 'Invalid encrypted backup.' }
        if ([Convert]::ToHexString($inputBytes[0..($header.Length-1)]) -ne [Convert]::ToHexString($header)) {
            throw 'Unknown backup format.'
        }
        $offset = $header.Length
        $nonce = [byte[]]::new(12)
        $tag = [byte[]]::new(16)
        $ciphertext = [byte[]]::new($inputBytes.Length-$offset-28)
        [Buffer]::BlockCopy($inputBytes, $offset, $nonce, 0, 12)
        [Buffer]::BlockCopy($inputBytes, $offset+12, $tag, 0, 16)
        [Buffer]::BlockCopy($inputBytes, $offset+28, $ciphertext, 0, $ciphertext.Length)
        $plaintext = [byte[]]::new($ciphertext.Length)
        $aes.Decrypt($nonce, $ciphertext, $tag, $plaintext, $header)
        [IO.File]::WriteAllBytes($OutputFile, $plaintext)
        [Array]::Clear($plaintext, 0, $plaintext.Length)
    }
    [Array]::Clear($inputBytes, 0, $inputBytes.Length)
} finally {
    $aes.Dispose()
    [Array]::Clear($key, 0, $key.Length)
}
Write-Output 'Completed authenticated backup transformation. Keep the key separate from the backup.'
