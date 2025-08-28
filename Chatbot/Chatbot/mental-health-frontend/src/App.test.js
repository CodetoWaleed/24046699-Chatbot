import { render, screen } from '@testing-library/react';
import App from './App';
import OpenAI from "openai"; // added: OpenAI SDK

test('renders learn react link', () => {
  render(<App />);
  const linkElement = screen.getByText(/learn react/i);
  expect(linkElement).toBeInTheDocument();
});