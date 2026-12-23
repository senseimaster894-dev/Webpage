def application(environ, start_response):
    html = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">

        <meta name="google-site-verification" content="MXHik2daGtX-Js4Ur1nxHqEwn9S9CgmfABRhU2gASjo" />

        <title>Haven - Maintenance</title>
    </head>
    <body>
        <h1>Haven</h1>
        <p>This demonstration website is temporarily
        undergoing a security review.</p>
    </body>
    </html>
    """

    start_response("200 OK", [
        ("Content-Type", "text/html; charset=utf-8")
    ])

    return [html.encode("utf-8")]