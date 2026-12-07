// Shows an error message, or nothing if there is no error.
export function ErrorMessage({ message }: { message: string }) {
  if (message === "") {
    return null;
  }
  return (
    <p className="error" role="alert">
      {message}
    </p>
  );
}
