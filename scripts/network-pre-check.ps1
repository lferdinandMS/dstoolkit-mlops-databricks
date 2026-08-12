param(
    [string]$CandidateRange = "10.40.0.0/16",
    [string[]]$KnownRanges = @(
        "10.0.0.0/16",
        "10.1.0.0/16",
        "10.139.0.0/16",
        "10.224.0.0/12"
    )
)

$ErrorActionPreference = "Stop"

function ConvertTo-UInt32 {
    param([string]$IpAddress)

    $bytes = [System.Net.IPAddress]::Parse($IpAddress).GetAddressBytes()
    [Array]::Reverse($bytes)
    return [System.BitConverter]::ToUInt32($bytes, 0)
}

function Get-NetworkBounds {
    param([string]$Cidr)

    $parts = $Cidr -split '/'
    if ($parts.Count -ne 2) {
        throw "Invalid CIDR: $Cidr"
    }

    $ip = $parts[0]
    $prefix = [int]$parts[1]

    $ipNum = ConvertTo-UInt32 -IpAddress $ip

    if ($prefix -eq 0) {
        $mask = 0
    }
    elseif ($prefix -eq 32) {
        $mask = [uint32]::MaxValue
    }
    else {
        $mask = ([uint32]::MaxValue -shl (32 - $prefix)) -band [uint32]::MaxValue
    }

    $network = $ipNum -band $mask
    $broadcast = $network -bor (([uint32]::MaxValue -bxor $mask) -band [uint32]::MaxValue)

    [pscustomobject]@{
        Start = $network
        End   = $broadcast
    }
}

function Test-IpRangeOverlap {
    param(
        [string]$A,
        [string]$B
    )

    try {
        $aBounds = Get-NetworkBounds -Cidr $A
        $bBounds = Get-NetworkBounds -Cidr $B

        return ($aBounds.Start -le $bBounds.End -and $bBounds.Start -le $aBounds.End)
    }
    catch {
        Write-Warning "Could not parse CIDR: $A or $B"
        return $false
    }
}

Write-Host "Checking candidate range: $CandidateRange" -ForegroundColor Cyan

$knownOverlap = @()
foreach ($range in $KnownRanges) {
    $overlap = Test-IpRangeOverlap -A $CandidateRange -B $range
    if ($overlap) {
        $knownOverlap += $range
        Write-Host "OVERLAP: $CandidateRange overlaps $range" -ForegroundColor Red
    }
    else {
        Write-Host "OK: $CandidateRange does NOT overlap $range" -ForegroundColor Green
    }
}

Write-Host "`nChecking Azure VNets in the current subscription..." -ForegroundColor Yellow
$vnetList = az network vnet list --query "[].{name:name,resourceGroup:resourceGroup,addressSpace:addressSpace.addressPrefixes}" -o json 2>$null | ConvertFrom-Json

$vnetOverlap = @()
if (-not $vnetList) {
    Write-Host "No VNets found in the current subscription, or Azure CLI is not logged in." -ForegroundColor Yellow
}
else {
    foreach ($vnet in $vnetList) {
        foreach ($cidr in $vnet.addressSpace) {
            $overlap = Test-IpRangeOverlap -A $CandidateRange -B $cidr
            if ($overlap) {
                $vnetOverlap += "$($vnet.name) [$cidr] in $($vnet.resourceGroup)"
                Write-Host "OVERLAP: $CandidateRange overlaps $($vnet.name) [$cidr] in $($vnet.resourceGroup)" -ForegroundColor Red
            }
            else {
                Write-Host "OK: $CandidateRange does NOT overlap $($vnet.name) [$cidr]" -ForegroundColor Green
            }
        }
    }
}

Write-Host "`n=== FINAL RESULT ===" -ForegroundColor Cyan
if ($knownOverlap.Count -gt 0 -or $vnetOverlap.Count -gt 0) {
    Write-Host "CONFIRMATION FAILED: candidate range overlaps an existing known or Azure VNet range." -ForegroundColor Red
}
else {
    Write-Host "No overlap found in the current subscription's known ranges or Azure VNets." -ForegroundColor Green
}

Write-Host "`nImportant: this does NOT prove there is no overlap with hub, on-prem, VPN, or ExpressRoute network ranges that are not visible in this subscription." -ForegroundColor Yellow
Write-Host "You still need network-owner confirmation for the following sources:" -ForegroundColor Yellow
Write-Host "  - Hub VNet / virtual WAN / peered networks"
Write-Host "  - On-prem routes"
Write-Host "  - VPN learned routes"
Write-Host "  - ExpressRoute learned routes"
Write-Host "  - Any route-advertised ranges from connected environments"
