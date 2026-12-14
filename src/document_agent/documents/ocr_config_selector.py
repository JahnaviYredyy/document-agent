class OCRConfigSelector:
    """Selects ocr configuration based on page characterstics"""

    def select_dpi(self,page)->int:
        """select rendering DPI based on the pdf page's"""
        page_width = float(page.mediabox.width)
        page_height = float(page.mediabox.height)

        width_inches = page_width/72        # 1 inch = 72 pdf points
        height_inches = page_height/72

        if width_inches <5.5 or height_inches <5.5:
            return 400
        else:
            return 300 
            
    def select_config(self,image)->dict:
        """Analyze a page image and select suitable ocr settings"""
        width,height = image.size
        config={
            "language":"eng",
            "dpi":300,
            "oem":1,
            "psm":3,
        }
        #identifies a narrow, receipt like page
        aspect_ratio = width / height
        if aspect_ratio<0.5:
            config["psm"]=6

        return config

    

