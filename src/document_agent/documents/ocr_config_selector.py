class OCRConfigSelector:
    """Selects ocr configuration based on page characterstics"""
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
