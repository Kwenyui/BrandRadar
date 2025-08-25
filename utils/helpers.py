def make_pdf_brief(title, summaries_by_handle, path="trend_brief.pdf"):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=14)
    pdf.cell(0, 10, txt=title, ln=True)
    pdf.ln(2)
    pdf.set_font("Arial", size=11)
    
    for handle, summary_data in summaries_by_handle.items():
        pdf.set_font("Arial", style="B", size=12)
        pdf.multi_cell(0, 7, f"Influencer: {handle}")
        pdf.set_font("Arial", size=11)
        
        # Extract and display multiple fields
        if isinstance(summary_data, dict):
            for key, value in summary_data.items():
                if key != 'handle':  # Skip handle if it's in the dict
                    pdf.multi_cell(0, 6, f"{key}: {value}")
                    pdf.ln(2)
        else:
            pdf.multi_cell(0, 6, str(summary_data))
        
        pdf.ln(5)
    
    pdf.output(path)
    return path