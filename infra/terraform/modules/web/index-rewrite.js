// CloudFront viewer-request function: S3 has no "index.html for a folder", so add it here.
//   /                      -> /index.html
//   /previews/pr-12        -> /previews/pr-12/index.html
//   /previews/pr-12/       -> /previews/pr-12/index.html
//   /some/client/route     -> /index.html (the React app reads the URL itself)
// Requests for real files (anything with a dot in the last segment) pass through unchanged.
function handler(event) {
  var request = event.request;
  var uri = request.uri;
  var preview = uri.match(/^\/previews\/pr-\d+/);
  var lastSegment = uri.substring(uri.lastIndexOf('/') + 1);

  if (lastSegment.indexOf('.') !== -1) {
    return request;
  }
  request.uri = (preview ? preview[0] : '') + '/index.html';
  return request;
}
