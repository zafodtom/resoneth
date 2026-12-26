import uvicorn

if __name__=="__main__":
    uvicorn.run("core.main:create_app",factory=True,host="0.0.0.0",port=8080,workers=1,
                ws_max_size=1024*1024, proxy_headers=False)

