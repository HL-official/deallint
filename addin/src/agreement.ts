const SLICE_SIZE = 4 * 1024 * 1024; // the most Word hands over at once

/** Get a copy of the open agreement from Word, including edits that are not saved yet. */
export async function readAgreement(): Promise<Blob> {
  const file = await answer<Office.File>((done) =>
    Office.context.document.getFileAsync(Office.FileType.Compressed, { sliceSize: SLICE_SIZE }, done),
  );
  try {
    const parts: BlobPart[] = [];
    for (let index = 0; index < file.sliceCount; index++) {
      const slice = await answer<Office.Slice>((done) => file.getSliceAsync(index, done));
      parts.push(new Uint8Array(slice.data));
    }
    return new Blob(parts);
  } finally {
    file.closeAsync(); // Word allows only two open copies, so always give this one back
  }
}

/** Word replies through a callback. This turns that into something we can await. */
function answer<T>(call: (done: (result: Office.AsyncResult<T>) => void) => void): Promise<T> {
  return new Promise((resolve, reject) =>
    call((result) =>
      result.status === Office.AsyncResultStatus.Succeeded
        ? resolve(result.value)
        : reject(new Error(`Word could not share the agreement. ${result.error.message}`)),
    ),
  );
}
