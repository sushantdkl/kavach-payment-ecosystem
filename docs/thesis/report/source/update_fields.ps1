# Open each Word document in Microsoft Word, update every field (contents,
# lists of figures and tables, page numbers), save it, and optionally export a
# PDF copy. Run after `node build.mjs`:
#
#   powershell -ExecutionPolicy Bypass -File update_fields.ps1 ..\Kavach_AI_Thesis_Final.docx
#   powershell -ExecutionPolicy Bypass -File update_fields.ps1 ..\*.docx -PdfDir C:\temp
param(
    [Parameter(Mandatory = $true, Position = 0)][string[]]$Paths,
    [string]$PdfDir = ""
)
$ErrorActionPreference = "Stop"
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    foreach ($pattern in $Paths) {
        foreach ($item in Get-ChildItem -Path $pattern) {
            $doc = $word.Documents.Open($item.FullName, $false, $false, $false)
            [void]$doc.Fields.Update()
            foreach ($toc in $doc.TablesOfContents) { [void]$toc.Update() }
            [void]$doc.Fields.Update()
            $doc.Save()
            if ($PdfDir) {
                $pdf = Join-Path $PdfDir ([System.IO.Path]::ChangeExtension($item.Name, ".pdf"))
                $doc.SaveAs2([string]$pdf, 17)   # 17 = wdFormatPDF; the .docx was saved above
                Write-Output "exported $pdf"
            }
            $pages = $doc.ComputeStatistics(2)
            $doc.Close([ref]0)
            Write-Output "updated $($item.Name) ($pages pages)"
        }
    }
}
finally {
    $word.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
