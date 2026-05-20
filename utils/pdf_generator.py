import pdfkit

path_to_wkhtmlpdf = r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe"

config = pdfkit.configuration(
    wkhtmltopdf=path_to_wkhtmlpdf
)

def generate_pdf(html_file, output_path):

    pdfkit.from_file(
        html_file,
        output_path,
        configuration=config
    )