param([switch]$SomenteValidar)
$ErrorActionPreference = 'Stop'
$supportPath = $PSScriptRoot
$basePath = Split-Path -Parent $supportPath
$analysisPath = Split-Path -Parent $basePath
$state = Get-Content -LiteralPath (Join-Path $supportPath 'estado_antes_formatacao.json') -Raw -Encoding UTF8 | ConvertFrom-Json -AsHashtable
$excel = $null
$workbook = $null
$results = [System.Collections.Generic.List[object]]::new()
try {
    $excel = New-Object -ComObject Excel.Application
    $excel.Visible = $false
    $excel.DisplayAlerts = $false
    $excel.AutomationSecurity = 3
    foreach ($extension in $(if ($SomenteValidar) { @('xlsx','xls') } else { @('xlsx') })) {
        $filePath = Join-Path $basePath ('Base_Thesium.' + $extension)
        $workbook = $excel.Workbooks.Open($filePath, 0, [bool]$SomenteValidar)
        if ($workbook.Worksheets.Count -ne $state.workbook.Count) { throw 'A quantidade de abas foi alterada.' }
        $verifiedCells = 0
        for ($sheetIndex = 1; $sheetIndex -le $workbook.Worksheets.Count; $sheetIndex++) {
            $sheet = $workbook.Worksheets.Item($sheetIndex)
            $name = [string]$sheet.Name
            if (-not $state.workbook.ContainsKey($name)) { throw "Aba inesperada: $name" }
            if (-not $SomenteValidar) {
                $used = $sheet.UsedRange
                $used.WrapText = $true
                $used.VerticalAlignment = -4160
                if ($name -ne 'Resumo') {
                    [void]$used.Columns.AutoFit()
                    for ($col = 1; $col -le $used.Columns.Count; $col++) {
                        $column = $used.Columns.Item($col)
                        if ($column.ColumnWidth -gt 70) { $column.ColumnWidth = 70 }
                        if ($column.ColumnWidth -lt 12) { $column.ColumnWidth = 12 }
                        $column.ColumnWidth = [Math]::Min(70, $column.ColumnWidth + 2)
                    }
                }
                [void]$used.Rows.AutoFit()
                for ($row = 1; $row -le $used.Rows.Count; $row++) {
                    $rowRange = $used.Rows.Item($row)
                    $rowRange.RowHeight = [Math]::Min(409.5, [Math]::Max(24, $rowRange.RowHeight + 6))
                }
                $headerRow = $(if ($name -eq 'Resumo') { 7 } else { 1 })
                if ($sheet.Rows.Item($headerRow).RowHeight -lt 36) { $sheet.Rows.Item($headerRow).RowHeight = 36 }
            }
            $expected = $state.workbook[$name]
            $range = $sheet.Range($sheet.Cells.Item(1,1),$sheet.Cells.Item($expected.rows,$expected.cols))
            $values = $range.Value2
            for ($r = 0; $r -lt $expected.rows; $r++) {
                for ($c = 0; $c -lt $expected.cols; $c++) {
                    $value = $values.GetValue($r+1,$c+1)
                    if ($null -eq $value) { $value = '' }
                    if ($value -cne $expected.values[$r][$c]) { throw "Valor alterado em $name linha $($r+1) coluna $($c+1)." }
                    if (-not ($value -is [string] -and $value.Length -eq 0)) { $verifiedCells++ }
                }
            }
        }
        if (-not $SomenteValidar) { $workbook.Save() }
        $results.Add([ordered]@{arquivo=[System.IO.Path]::GetFileName($filePath);excel_versao=$excel.Version;abas=$workbook.Worksheets.Count;valores_conferidos=$verifiedCells;abertura='Microsoft Excel';integridade='Preservada'})
        $workbook.Close($false)
        $workbook = $null
    }
    foreach ($relativePath in $state.csv.Keys) {
        $csvPath = Join-Path $analysisPath $relativePath
        $expectedHeader = ($state.csv[$relativePath].text -split "`r?`n")[0] -split ';'
        $workbook = $excel.Workbooks.Open($csvPath,0,$true)
        $sheet = $workbook.Worksheets.Item(1)
        if ($sheet.UsedRange.Columns.Count -ne $expectedHeader.Count) { throw "CSV abriu com delimitador incorreto: $relativePath" }
        for ($c=0; $c -lt $expectedHeader.Count; $c++) {
            if ($sheet.Cells.Item(1,$c+1).Value2 -cne $expectedHeader[$c]) { throw "Cabeçalho alterado em $relativePath" }
        }
        if ($relativePath -like '04_*') {
            if ($sheet.Cells.Item(2,3).Value2 -cne 'Educação') { throw 'Acentuação incorreta na abertura do CSV pelo Excel.' }
        }
        $results.Add([ordered]@{arquivo=$relativePath;abertura='Microsoft Excel - abertura direta';linhas=$sheet.UsedRange.Rows.Count;colunas=$sheet.UsedRange.Columns.Count;codificacao='UTF-8 com BOM'})
        $workbook.Close($false)
        $workbook=$null
    }
    $results | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $supportPath 'validacao_excel.json') -Encoding utf8
    $results | ConvertTo-Json -Depth 5
}
finally {
    if ($null -ne $workbook) { $workbook.Close($false) }
    if ($null -ne $excel) {
        $excel.Quit()
        [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($excel)
    }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
