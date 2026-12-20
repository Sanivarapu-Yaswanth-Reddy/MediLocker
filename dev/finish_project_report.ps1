# Opens the report in Word, fills in the index (table of contents) and page numbers, saves it, and exports a PDF.
#   powershell -File dev\finish_project_report.ps1 <full path to .docx> [index font size] [space after each index line]
param([string]$Docx, [double]$TocSize = 10.5, [double]$TocAfter = 2)
$pdf = [System.IO.Path]::ChangeExtension($Docx, ".pdf")
$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    $doc = $word.Documents.Open($Docx)
    $doc.Fields.Update() | Out-Null
    foreach ($toc in $doc.TablesOfContents) {
        $toc.Update()
        $toc.Range.ParagraphFormat.SpaceBefore = 0
        $toc.Range.ParagraphFormat.SpaceAfter = $TocAfter
        $toc.Range.ParagraphFormat.LineSpacingRule = 0   # single
        $toc.Range.Font.Size = $TocSize
    }
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.UpdatePageNumbers() }
    $doc.Save()
    $doc.ExportAsFixedFormat($pdf, 17)   # 17 = PDF
    $doc.Close()
    "pdf: $pdf"
} finally {
    $word.Quit()
}
